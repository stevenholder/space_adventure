package defs

import (
	"fmt"
	"math"

	"space-adventure/server/internal/protocol"
)

// Placement is one entity (npc or target) composed from a zone's local
// tangent frame into world space.
type Placement struct {
	Type string // "npc" | "target"
	Def  string
	Pos  [3]float64
	Quat [4]float64
	// Grade (Phase 33) is a node's yield grade, the zone default resolved:
	// the entity's own, else 1 in a safe zone and 3 in a contested one.
	Grade int
	Route [][3]float64
	Jobs  map[int]ResidentJob
	Place string // whose people they are: Zone.Place
	// Floor is the point of the plane they walk on that is nearest to the planet's middle: in a yard (yard.go), on a station.
	// Without one they follow the ground.
	Floor [3]float64
}

// jobs are what e does at the stops of its route; world takes the points they
// face out of the frame they are written in.
func (e *ZoneEntity) jobs(world func([3]float64) [3]float64) (map[int]ResidentJob, error) {
	if len(e.Jobs) == 0 {
		return nil, nil
	}
	jobs := make(map[int]ResidentJob)
	for _, job := range e.Jobs {
		if _, dup := jobs[job.Stop]; dup || job.Stop < 0 || job.Stop >= len(e.Route) {
			return nil, fmt.Errorf("invalid activity stop for %s", e.Def)
		}
		switch job.Action {
		case "load", "deliver", "shop", "forge", "service", "signal", "watch", "meet", "operate", "repair":
		default:
			return nil, fmt.Errorf("unknown resident action %q", job.Action)
		}
		for _, v := range job.Face {
			if !isFinite(v) && v != onGround {
				return nil, fmt.Errorf("invalid activity target for %s", e.Def)
			}
		}
		job.Face = world(job.Face)
		jobs[job.Stop] = job
	}
	return jobs, nil
}

// vec3 helpers — the composition below follows docs/GDD.md "Static
// colliders" -> "Authoring frame" verbatim.

func vAdd(a, b [3]float64) [3]float64 {
	return [3]float64{a[0] + b[0], a[1] + b[1], a[2] + b[2]}
}

func vScale(a [3]float64, s float64) [3]float64 {
	return [3]float64{a[0] * s, a[1] * s, a[2] * s}
}

func vDot(a, b [3]float64) float64 {
	return a[0]*b[0] + a[1]*b[1] + a[2]*b[2]
}

func vCross(a, b [3]float64) [3]float64 {
	return [3]float64{
		a[1]*b[2] - a[2]*b[1],
		a[2]*b[0] - a[0]*b[2],
		a[0]*b[1] - a[1]*b[0],
	}
}

func vLen(a [3]float64) float64 {
	return math.Sqrt(vDot(a, a))
}

func vNormalize(a [3]float64) [3]float64 {
	l := vLen(a)
	if l == 0 {
		return a
	}
	return vScale(a, 1/l)
}

// quat is (x, y, z, w).
type quat [4]float64

// quatFromBasis builds the rotation whose local +x, +y, +z axes map to the
// given world-space basis vectors (which must be orthonormal and
// right-handed).
func quatFromBasis(ex, ey, ez [3]float64) quat {
	// Standard rotation-matrix-to-quaternion conversion. Columns of the
	// matrix are ex, ey, ez.
	m00, m01, m02 := ex[0], ey[0], ez[0]
	m10, m11, m12 := ex[1], ey[1], ez[1]
	m20, m21, m22 := ex[2], ey[2], ez[2]

	trace := m00 + m11 + m22
	var q quat
	if trace > 0 {
		s := 0.5 / math.Sqrt(trace+1.0)
		q[3] = 0.25 / s
		q[0] = (m21 - m12) * s
		q[1] = (m02 - m20) * s
		q[2] = (m10 - m01) * s
	} else if m00 > m11 && m00 > m22 {
		s := 2.0 * math.Sqrt(1.0+m00-m11-m22)
		q[3] = (m21 - m12) / s
		q[0] = 0.25 * s
		q[1] = (m01 + m10) / s
		q[2] = (m02 + m20) / s
	} else if m11 > m22 {
		s := 2.0 * math.Sqrt(1.0+m11-m00-m22)
		q[3] = (m02 - m20) / s
		q[0] = (m01 + m10) / s
		q[1] = 0.25 * s
		q[2] = (m12 + m21) / s
	} else {
		s := 2.0 * math.Sqrt(1.0+m22-m00-m11)
		q[3] = (m10 - m01) / s
		q[0] = (m02 + m20) / s
		q[1] = (m12 + m21) / s
		q[2] = 0.25 * s
	}
	return q
}

// quatFromAxisAngle builds a rotation of angleRad radians about axis
// (assumed unit length).
func quatFromAxisAngle(axis [3]float64, angleRad float64) quat {
	half := angleRad / 2
	s := math.Sin(half)
	return quat{axis[0] * s, axis[1] * s, axis[2] * s, math.Cos(half)}
}

// quatMul returns a*b (apply b first, then a — standard Hamilton product).
func quatMul(a, b quat) quat {
	return quat{
		a[3]*b[0] + a[0]*b[3] + a[1]*b[2] - a[2]*b[1],
		a[3]*b[1] - a[0]*b[2] + a[1]*b[3] + a[2]*b[0],
		a[3]*b[2] + a[0]*b[1] - a[1]*b[0] + a[2]*b[3],
		a[3]*b[3] - a[0]*b[0] - a[1]*b[1] - a[2]*b[2],
	}
}

// turn is v turned by q.
func (q quat) turn(v [3]float64) [3]float64 {
	u := [3]float64{q[0], q[1], q[2]}
	t := vScale(vCross(u, v), 2)
	return vAdd(v, vAdd(vScale(t, q[3]), vCross(u, t)))
}

// ComposeZone transforms a zone's locally-authored colliders and entities
// (local tangent frame) into world-space colliders and placements, per
// docs/GDD.md "Static colliders" -> "Authoring frame".
func ComposeZone(z Zone, radius func([3]float64) float64) (colliders []protocol.Collider, placements []Placement, props []protocol.Prop, err error) {
	// Zone files are hand-authored, so this is the likelier source of a bad
	// number than the wire. A non-finite value here survives the composition
	// and ends up in the sim's push-out, which writes it into the player's
	// position — and positions are persisted, so it outlives the session.
	// Fail the load instead: a zone that will not compose is a startup error,
	// not a runtime surprise.
	for i, c := range z.Colliders {
		for j := 0; j < 3; j++ {
			if !isFinite(c.Pos[j]) || !isFinite(c.Half[j]) {
				return nil, nil, nil, fmt.Errorf("zone %s: collider %d has a non-finite pos/half", z.ID, i)
			}
		}
		if !isFinite(c.Yaw) {
			return nil, nil, nil, fmt.Errorf("zone %s: collider %d has a non-finite yaw", z.ID, i)
		}
	}
	for i, e := range z.Entities {
		for j := 0; j < 3; j++ {
			if !isFinite(e.Pos[j]) && e.Pos[j] != onGround {
				return nil, nil, nil, fmt.Errorf("zone %s: entity %d (%s) has a non-finite pos", z.ID, i, e.Def)
			}
		}
		if !isFinite(e.Yaw) {
			return nil, nil, nil, fmt.Errorf("zone %s: entity %d (%s) has a non-finite yaw", z.ID, i, e.Def)
		}
	}
	for i, p := range z.Props {
		for j := 0; j < 3; j++ {
			if !isFinite(p.Pos[j]) {
				return nil, nil, nil, fmt.Errorf("zone %s: prop %d (%s) has a non-finite pos", z.ID, i, p.Asset)
			}
		}
		if !isFinite(p.Yaw) || !isFinite(p.Scale) {
			return nil, nil, nil, fmt.Errorf("zone %s: prop %d (%s) has a non-finite yaw/scale", z.ID, i, p.Asset)
		}
		if p.Asset == "" {
			return nil, nil, nil, fmt.Errorf("zone %s: prop %d has no asset id", z.ID, i)
		}
	}
	for j := 0; j < 3; j++ {
		if !isFinite(z.OriginDir[j]) {
			return nil, nil, nil, fmt.Errorf("zone %s: non-finite origin_dir", z.ID)
		}
	}

	// zone frame, once per zone
	up := vNormalize(z.OriginDir)
	ref := [3]float64{0, 0, 1}
	if math.Abs(vDot(ref, up)) > 0.999 {
		ref = [3]float64{1, 0, 0}
	}
	north := vNormalize(vAdd(ref, vScale(up, -vDot(ref, up))))
	east := vCross(up, north)
	base := radius(up)
	if z.Level != nil {
		base = *z.Level
	}
	origin := vScale(up, base)

	// worldTransform composes one local point/yaw into a world position and
	// quaternion, per object, re-deriving its own frame at its own position.
	height := radius
	if z.Even {
		height = func([3]float64) float64 { return base }
	}
	worldTransform := func(p [3]float64, yawDeg float64) ([3]float64, quat) {
		dir := vNormalize(vAdd(origin, vAdd(vScale(east, p[0]), vScale(north, p[2]))))
		over := 0.
		if p[1] == onGround {
			over = radius(dir)
		} else {
			over = height(dir) + p[1]
		}
		worldPos := vScale(dir, over)

		northP := vNormalize(vAdd(north, vScale(dir, -vDot(north, dir))))
		eastP := vCross(dir, northP)

		frameQuat := quatFromBasis(eastP, dir, northP)
		localQuat := quatFromAxisAngle([3]float64{0, 1, 0}, yawDeg*math.Pi/180)
		worldQuat := quatMul(frameQuat, localQuat)

		return worldPos, worldQuat
	}

	colliders = make([]protocol.Collider, 0, len(z.Colliders))
	for _, c := range z.Colliders {
		var kind uint8
		switch c.Kind {
		case "box":
			kind = protocol.ColliderBox
		case "sphere":
			kind = protocol.ColliderSphere
		case "tread":
			kind = protocol.ColliderTread
		default:
			return nil, nil, nil, fmt.Errorf("defs: zone %q: unknown collider kind %q", z.ID, c.Kind)
		}

		pos, q := worldTransform(c.Pos, c.Yaw)
		colliders = append(colliders, protocol.Collider{
			Kind:   kind,
			Center: [3]float32{float32(pos[0]), float32(pos[1]), float32(pos[2])},
			Half:   [3]float32{float32(c.Half[0]), float32(c.Half[1]), float32(c.Half[2])},
			Quat:   [4]float32{float32(q[0]), float32(q[1]), float32(q[2]), float32(q[3])},
		})
	}

	placements = make([]Placement, 0, len(z.Entities))
	settle := func(e ZoneEntity, worldTransform func([3]float64, float64) ([3]float64, quat)) error {
		pos, q := worldTransform(e.Pos, e.Yaw)
		var route [][3]float64
		for _, stop := range e.Route {
			for _, v := range stop {
				if !isFinite(v) && v != onGround {
					return fmt.Errorf("zone %s: non-finite stop for %s", z.ID, e.Def)
				}
			}
			dest, _ := worldTransform(stop, 0)
			route = append(route, dest)
		}
		jobs, err := e.jobs(func(p [3]float64) [3]float64 { at, _ := worldTransform(p, 0); return at })
		if err != nil {
			return fmt.Errorf("zone %s: %w", z.ID, err)
		}
		placements = append(placements, Placement{
			Type:  e.Type,
			Def:   e.Def,
			Pos:   pos,
			Quat:  [4]float64(q),
			Grade: nodeGrade(z, e),
			Route: route,
			Jobs:  jobs,
			Place: z.Place,
		})
		return nil
	}
	for _, e := range z.Entities {
		if err := settle(e, worldTransform); err != nil {
			return nil, nil, nil, err
		}
	}

	// Props ride the same worldTransform as colliders and entities, so a prop
	// authored at (12, 0, 11) stands exactly where a collider authored at
	// (12, 0, 11) would -- which is the only reason the numbers in a zone file
	// can be read off against each other.
	props = make([]protocol.Prop, 0, len(z.Props))
	for _, p := range z.Props {
		pos, q := worldTransform(p.Pos, p.Yaw)
		scale := p.Scale
		if scale == 0 {
			scale = 1
		}
		props = append(props, protocol.Prop{
			Asset: p.Asset,
			Pos:   [3]float32{float32(pos[0]), float32(pos[1]), float32(pos[2])},
			Quat:  [4]float32{float32(q[0]), float32(q[1]), float32(q[2]), float32(q[3])},
			Scale: float32(scale),
		})
	}

	stand := func(p Piece, pos [3]float64, q quat) {
		cs, prop := p.stand(pos, q)
		colliders, props = append(colliders, cs...), append(props, prop)
		for _, m := range p.Points {
			turned := quatMul(q, turnY(m.Yaw))
			placements = append(placements, Placement{Type: MarkEntity, Def: m.Name, Pos: vAdd(pos, q.turn(m.Pos)), Quat: [4]float64(turned)})
		}
	}
	for _, p := range z.Pieces {
		pos, q := worldTransform(p.Pos, p.Yaw)
		stand(p, pos, q)
	}
	for _, y := range z.Yards {
		pos, q := worldTransform(y.Pos, y.Yaw)
		for _, p := range y.Put {
			stand(p.piece, vAdd(pos, q.turn(p.At)), quatMul(q, turnY(p.Yaw)))
		}
		for _, e := range y.People {
			if err := settle(e, func(p [3]float64, yaw float64) ([3]float64, quat) {
				return vAdd(pos, q.turn(p)), quatMul(q, turnY(yaw))
			}); err != nil {
				return nil, nil, nil, err
			}
			who := &placements[len(placements)-1]
			who.Floor = vAdd(pos, q.turn([3]float64{0, e.Pos[1], 0}))
		}
	}

	return colliders, placements, props, nil
}

// isFinite reports whether v is neither NaN nor an infinity.
func isFinite(v float64) bool { return !math.IsNaN(v) && !math.IsInf(v, 0) }

// nodeGrade is a placed node's yield grade (Phase 33): its own, clamped to
// 1–MaxGrade, else the zone's security default.
func nodeGrade(z Zone, e ZoneEntity) int {
	if e.Type != "node" {
		return 0
	}
	if e.Grade > 0 {
		return min(e.Grade, MaxGrade)
	}
	if z.Security == "safe" {
		return 1
	}
	return 3
}
