package defs

import (
	"fmt"
	"slices"
	"strings"
)

type Specialization struct {
	Activity string          `json:"activity"`
	Items    []string        `json:"items"`
	Ranks    []SpecialtyRank `json:"ranks"`
}

type SpecialtyRank struct {
	Level   int    `json:"level"`
	Name    string `json:"name"`
	Percent int    `json:"percent"`
}

func (s *Specialization) At(level int) SpecialtyRank {
	active := s.Ranks[0]
	for _, rank := range s.Ranks {
		if level < rank.Level {
			break
		}
		active = rank
	}
	return active
}

// Resolve families once. The client gets the same concrete output IDs as the
// XP and duration paths, independent of how many recipes make an item.
func (reg *Registry) prepareSpecializations() error {
	owners := map[[2]string]string{}
	for _, sk := range reg.Skills {
		s := sk.Specialization
		if s == nil {
			continue
		}
		switch s.Activity {
		case "weapon":
			// Percent of maximum durability lost per repair.
			s.Ranks = []SpecialtyRank{{1, "Basic upkeep", 3}, {3, "Field maintenance", 2}, {10, "Precision repair", 1}}
		case "industry":
			// Percent saved on remaining production time.
			s.Ranks = []SpecialtyRank{{1, "Trainee", 0}, {3, "Apprentice", 4}, {10, "Technician", 8}, {25, "Specialist", 12}, {50, "Expert", 16}, {75, "Master", 20}, {99, "Grandmaster", 25}}
		default:
			return fmt.Errorf("unknown specialization activity for %s", sk.ID)
		}
		patterns := s.Items
		s.Items = nil
		for _, pat := range patterns {
			found := false
			for _, r := range reg.Recipes {
				id := r.Output.Vehicle
				if id == "" {
					id = r.Output.Item
				}
				if id != pat && !(strings.HasSuffix(pat, ".*") && strings.HasPrefix(id, strings.TrimSuffix(pat, "*"))) {
					continue
				}
				found = true
				key := [2]string{s.Activity, id}
				if prior := owners[key]; prior != "" {
					if prior != sk.ID {
						return fmt.Errorf("%s trains both %s and %s", id, prior, sk.ID)
					}
					continue
				}
				owners[key] = sk.ID
				s.Items = append(s.Items, id)
			}
			if !found {
				return fmt.Errorf("%s has no output matching %s", sk.ID, pat)
			}
		}
		slices.Sort(s.Items)
	}
	for _, r := range reg.Recipes {
		if r.Specialist == "" && r.Rank == 0 {
			continue
		}
		id := r.Output.Item
		if r.Output.Vehicle != "" {
			id = r.Output.Vehicle
		}
		sk := reg.Specialty("industry", id)
		if sk == nil || sk.ID != r.Specialist || r.Rank <= 1 || sk.Specialization.At(r.Rank).Level != r.Rank {
			return fmt.Errorf("invalid manufacturing requirement for %s", r.ID)
		}
	}
	return nil
}

func (reg *Registry) Specialty(activity, item string) *Skill {
	for i := range reg.Skills {
		sk := &reg.Skills[i]
		if s := sk.Specialization; s != nil && s.Activity == activity && slices.Contains(s.Items, item) {
			return sk
		}
	}
	return nil
}
