package defs

import (
	"errors"
	"math"

	"space-adventure/server/internal/terrain"
)

// Day is how a planet turns (docs/SOLAR-SYSTEM.md "How a place turns"): once in
// Length seconds about Pole, by the right hand.
type Day struct {
	Length float64    `json:"length"`
	Pole   [3]float64 `json:"pole"`
}

func (d *Day) check() error {
	switch l := terrain.Vec(d.Pole).Len(); {
	case !(d.Length >= 60): // NaN too
		return errors.New("a day shorter than a minute")
	case !(math.Abs(l-1) < .001):
		return errors.New("a pole that is no direction")
	}
	d.Pole = terrain.Normalize(d.Pole)
	return nil
}

// Turn is the rotation (x, y, z, w) from p's axes to the system's at t, in Unix
// seconds. A place without a day stands still.
func (p *Place) Turn(t float64) [4]float64 {
	if p.Day == nil {
		return [4]float64{0, 0, 0, 1}
	}
	n := t / p.Day.Length
	sin, cos := math.Sincos(math.Pi * (n - math.Floor(n))) // of half the angle
	return [4]float64{p.Day.Pole[0] * sin, p.Day.Pole[1] * sin, p.Day.Pole[2] * sin, cos}
}

// Spin is how fast p turns, in rad/s about its pole: the same for its own axes
// and the system's.
func (p *Place) Spin() terrain.Vec {
	if p.Day == nil {
		return terrain.Vec{}
	}
	return terrain.Vec(p.Day.Pole).Scale(2 * math.Pi / p.Day.Length)
}
