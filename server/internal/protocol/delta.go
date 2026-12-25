package protocol

import (
	"encoding/binary"
	"fmt"
	"math"
	"slices"
)

// `snapshot_delta` (PROTOCOL.md "Snapshots that carry only what changed",
// #486): the rows that changed since the tick before, packed, made once per
// tick for everybody. What a client predicts from, its own body and the
// vehicle it sits in, goes in front of it as exact rows.

// SnapshotKind says what a snapshot_delta builds on.
const (
	SnapshotDelta uint8 = 0 // the snapshot of the tick before
	SnapshotFull  uint8 = 1 // nothing
)

// Bits of a packed row's mask: which fields follow, in this order.
const (
	packPos uint8 = 1 << iota
	packQuat
	packVel
	packSeat
	packHealth
	packFlags
	packPitch
	packWide // pos and vel are f32: too far or too fast for the short form
)

const (
	posStep   = 1.0 / 512 // metres; 24 bits reach 16 km each way
	posLimit  = 1<<23 - 1
	velStep   = 1.0 / 64 // m/s; 16 bits reach 512 m/s
	velLimit  = 1<<15 - 1
	quatLimit = 1<<14 - 1 // a component of at most 1/√2, in 15 bits
	quatValid = 1 << 47
)

// PackedEntity is an entity row as it goes on the wire packed. Two rows a
// client could not tell apart are equal. The zero value is what a row of a
// full snapshot starts from.
type PackedEntity struct {
	wide     bool
	pos, vel [3]uint32
	quat     uint64 // 0: no rotation at all (0,0,0,0)
	parent   uint32
	seat     uint16
	health   uint16
	flags    uint8
	pitch    int8
}

// Pack rounds e to what the packed row can say.
func Pack(e Entity) PackedEntity {
	p := PackedEntity{quat: packQuatBits(e.Quat), parent: e.ParentID, seat: e.Seat, health: e.Health, flags: e.Flags, pitch: e.PitchQ}
	for i := range 3 {
		// Written so that NaN is wide too.
		if !(math.Abs(float64(e.Pos[i])) < posLimit*posStep) || !(math.Abs(float64(e.Vel[i])) < velLimit*velStep) {
			p.wide = true
		}
	}
	for i := range 3 {
		if p.wide {
			p.pos[i], p.vel[i] = math.Float32bits(e.Pos[i]), math.Float32bits(e.Vel[i])
			continue
		}
		p.pos[i] = uint32(int32(math.RoundToEven(float64(e.Pos[i]) / posStep)))
		p.vel[i] = uint32(int32(math.RoundToEven(float64(e.Vel[i]) / velStep)))
	}
	return p
}

// Entity is the row a client makes of p.
func (p PackedEntity) Entity(id uint32) Entity {
	e := Entity{ID: id, Quat: unpackQuatBits(p.quat), ParentID: p.parent, Seat: p.seat, Health: p.health, Flags: p.flags, PitchQ: p.pitch}
	for i := range 3 {
		if p.wide {
			e.Pos[i], e.Vel[i] = math.Float32frombits(p.pos[i]), math.Float32frombits(p.vel[i])
			continue
		}
		e.Pos[i] = float32(float64(int32(p.pos[i])) * posStep)
		e.Vel[i] = float32(float64(int32(p.vel[i])) * velStep)
	}
	return e
}

// packQuatBits is q in 48 bits: the three smaller components, 15 bits each,
// which one is missing in 2, and a bit that is always set. q and -q are the
// same rotation, so the missing one can be positive.
func packQuatBits(q [4]float32) uint64 {
	big, n := 0, 0.0
	for i, c := range q {
		n += float64(c) * float64(c)
		if math.Abs(float64(c)) > math.Abs(float64(q[big])) {
			big = i
		}
	}
	if !(n > 1e-6) || math.IsInf(n, 0) {
		return 0
	}
	scale := math.Sqrt2 * quatLimit / math.Sqrt(n)
	if q[big] < 0 {
		scale = -scale
	}
	bits, shift := uint64(quatValid)|uint64(big)<<45, 0
	for i, c := range q {
		if i != big {
			v := int64(math.RoundToEven(float64(c)*scale)) + quatLimit
			bits |= uint64(min(max(v, 0), 2*quatLimit)) << shift
			shift += 15
		}
	}
	return bits
}

func unpackQuatBits(bits uint64) (q [4]float32) {
	if bits&quatValid == 0 {
		return q
	}
	big, rest := int(bits>>45&3), 1.0
	for i := range q {
		if i != big {
			c := float64(int64(bits&(1<<15-1))-quatLimit) / (math.Sqrt2 * quatLimit)
			bits >>= 15
			q[i] = float32(c)
			rest -= c * c
		}
	}
	q[big] = float32(math.Sqrt(max(rest, 0)))
	return q
}

// AppendPacked appends the row that turns base into p.
func AppendPacked(b []byte, id uint32, p, base PackedEntity) []byte {
	b = binary.AppendUvarint(b, uint64(id))
	at := len(b)
	b = append(b, 0)
	var mask uint8
	if p.wide {
		mask |= packWide
	}
	if p.pos != base.pos || p.wide != base.wide {
		mask |= packPos
		for _, v := range p.pos {
			if p.wide {
				b = putU32(b, v)
			} else {
				b = append(b, byte(v), byte(v>>8), byte(v>>16))
			}
		}
	}
	if p.quat != base.quat {
		mask |= packQuat
		b = putU32(b, uint32(p.quat))
		b = putU16(b, uint16(p.quat>>32))
	}
	if p.vel != base.vel || p.wide != base.wide {
		mask |= packVel
		for _, v := range p.vel {
			if p.wide {
				b = putU32(b, v)
			} else {
				b = putU16(b, uint16(v))
			}
		}
	}
	if p.parent != base.parent || p.seat != base.seat {
		mask |= packSeat
		b = putU32(b, p.parent)
		b = putU16(b, p.seat)
	}
	if p.health != base.health {
		mask |= packHealth
		b = putU16(b, p.health)
	}
	if p.flags != base.flags {
		mask |= packFlags
		b = append(b, p.flags)
	}
	if p.pitch != base.pitch {
		mask |= packPitch
		b = append(b, byte(p.pitch))
	}
	b[at] = mask
	return b
}

// AppendDeltaHeader starts a snapshot_delta frame for one client: own are its
// exact rows, its body first. The shared part follows.
func AppendDeltaHeader(b []byte, tick uint32, ack uint16, kind uint8, own []Entity) []byte {
	b = putU16(b, MsgSnapshotDelta)
	b = putU32(b, tick)
	b = putU16(b, ack)
	b = append(b, kind, uint8(len(own)))
	for _, e := range own {
		b = AppendEntity(b, e)
	}
	return b
}

// SnapshotTable puts a client's whole snapshot together again.
type SnapshotTable struct {
	tick uint32
	on   bool // a full one has come
	ids  []uint32
	rows map[uint32]PackedEntity
}

type reader struct {
	b   []byte
	bad bool
}

func (r *reader) take(n int) []byte {
	if len(r.b) < n {
		r.bad = true
		return make([]byte, n)
	}
	v := r.b[:n]
	r.b = r.b[n:]
	return v
}
func (r *reader) u8() uint8   { return r.take(1)[0] }
func (r *reader) u16() uint16 { return binary.LittleEndian.Uint16(r.take(2)) }
func (r *reader) u32() uint32 { return binary.LittleEndian.Uint32(r.take(4)) }
func (r *reader) id() uint32 {
	v, n := binary.Uvarint(r.b)
	if n <= 0 || v > math.MaxUint32 {
		r.bad = true
		return 0
	}
	r.b = r.b[n:]
	return uint32(v)
}

// Apply reads a snapshot_delta payload and returns the whole snapshot, the
// client's own exact rows first. False: it builds on one this client does not
// have, and waits for the next full one.
func (t *SnapshotTable) Apply(payload []byte) (Snapshot, bool, error) {
	r := &reader{b: payload}
	s := Snapshot{Tick: r.u32(), AckSeq: r.u16()}
	kind, n := r.u8(), int(r.u8())
	own := make([]Entity, 0, n)
	for range n {
		var one Snapshot
		one, err := DecodeSnapshot(append(make([]byte, 6, 8+EntitySize), append([]byte{1, 0}, r.take(EntitySize)...)...))
		if err != nil {
			return s, false, err
		}
		own = append(own, one.Entities[0])
	}
	if r.bad || kind > SnapshotFull {
		return s, false, fmt.Errorf("%w: snapshot_delta header", ErrBadPayload)
	}
	if kind == SnapshotFull {
		t.ids, t.rows, t.on = t.ids[:0], map[uint32]PackedEntity{}, true
	} else if !t.on || s.Tick != t.tick+1 {
		t.on = false
		return s, false, nil
	}
	for range r.u16() {
		id := r.id()
		delete(t.rows, id)
		t.ids = slices.DeleteFunc(t.ids, func(v uint32) bool { return v == id })
	}
	for range r.u16() {
		id, mask := r.id(), r.u8()
		if r.bad {
			break
		}
		p, known := t.rows[id]
		if !known {
			t.ids = append(t.ids, id)
		}
		p.wide = mask&packWide != 0
		if mask&packPos != 0 {
			for i := range p.pos {
				if p.wide {
					p.pos[i] = r.u32()
				} else {
					v := r.take(3)
					p.pos[i] = uint32(int32(uint32(v[0])<<8|uint32(v[1])<<16|uint32(v[2])<<24) >> 8)
				}
			}
		}
		if mask&packQuat != 0 {
			p.quat = uint64(r.u32())
			p.quat |= uint64(r.u16()) << 32
		}
		if mask&packVel != 0 {
			for i := range p.vel {
				if p.wide {
					p.vel[i] = r.u32()
				} else {
					p.vel[i] = uint32(int32(int16(r.u16())))
				}
			}
		}
		if mask&packSeat != 0 {
			p.parent, p.seat = r.u32(), r.u16()
		}
		if mask&packHealth != 0 {
			p.health = r.u16()
		}
		if mask&packFlags != 0 {
			p.flags = r.u8()
		}
		if mask&packPitch != 0 {
			p.pitch = int8(r.u8())
		}
		t.rows[id] = p
	}
	if r.bad || len(r.b) != 0 {
		t.on = false
		return s, false, fmt.Errorf("%w: snapshot_delta rows", ErrBadPayload)
	}
	t.tick = s.Tick
	s.Entities = own
	for _, id := range t.ids {
		if !slices.ContainsFunc(own, func(e Entity) bool { return e.ID == id }) {
			s.Entities = append(s.Entities, t.rows[id].Entity(id))
		}
	}
	return s, true, nil
}

// AppendID appends an entity ID as packed rows name it.
func AppendID(b []byte, id uint32) []byte { return binary.AppendUvarint(b, uint64(id)) }
