package sim

import (
	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/terrain"
)

// Crossing turns what one place says into what another says of the same thing at
// the same moment (docs/SOLAR-SYSTEM.md "A border that turns"). One of the two
// is open space, which does not turn.
//
//	position = Turn·old + Offset
//	velocity = Turn·old + Spin × (position − Middle)
type Crossing struct {
	Turn   Quat
	Offset Vec
	Spin   Vec // rad/s
	Middle Vec // the planet's, in the new place
}

// NewCrossing is from one place to another at t, in Unix seconds.
func NewCrossing(from, to *defs.Place, t float64) Crossing {
	if from == to { // what stays where it is
		return Crossing{Turn: Quat{0, 0, 0, 1}}
	}
	c := Crossing{Turn: Quat(from.Turn(t)), Offset: Vec(from.Origin).Sub(Vec(to.Origin)), Spin: from.Spin()}
	if from.Space() {
		q := to.Turn(t)
		c.Turn = Quat{-q[0], -q[1], -q[2], q[3]}
		c.Offset, c.Spin = Rotate(c.Turn, c.Offset), to.Spin().Scale(-1)
		return c
	}
	c.Middle = c.Offset
	return c
}

func (c Crossing) Pos(p Vec) Vec { return Rotate(c.Turn, p).Add(c.Offset) }

// Vel is the velocity v of something that is at pos of the new place.
func (c Crossing) Vel(v, pos Vec) Vec {
	return Rotate(c.Turn, v).Add(terrain.Cross(c.Spin, pos.Sub(c.Middle)))
}

// Quat is an attitude.
func (c Crossing) Quat(q Quat) Quat { return QuatMul(c.Turn, q) }
