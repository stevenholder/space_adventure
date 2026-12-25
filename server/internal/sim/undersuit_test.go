package sim

import (
	"testing"

	"space-adventure/server/internal/defs"
	"space-adventure/server/internal/store"
)

// GDD "Undersuits": whoever carries none is issued the standard one, worn;
// whoever carries any keeps what they chose, bare included; it cannot be sold.
func TestIssueUndersuit(t *testing.T) {
	reg, err := defs.Load()
	if err != nil {
		t.Fatal(err)
	}
	p := &store.Player{}
	IssueUndersuit(p, reg)
	if len(p.Inventory) != 1 || p.Equipped[SlotUnder].Item != StandardUndersuit {
		t.Fatalf("issued: %+v %+v", p.Inventory, p.Equipped)
	}
	if err := Equip(p, SlotUnder, "", reg); err != nil {
		t.Fatal(err)
	}
	IssueUndersuit(p, reg)
	if len(p.Inventory) != 1 || len(p.Equipped) != 0 {
		t.Fatalf("taken off, it stays off and there is one: %+v %+v", p.Inventory, p.Equipped)
	}
	if v := reg.Items[StandardUndersuit].Value; v != 0 {
		t.Fatalf("the issued suit is worth %d", v)
	}
	other := &store.Player{}
	if err := AddItem(other, "undersuit.camo.grey", 1, reg); err != nil {
		t.Fatal(err)
	}
	if IssueUndersuit(other, reg); len(other.Inventory) != 1 {
		t.Fatalf("issued to a player who has one: %+v", other.Inventory)
	}
	if err := Equip(other, "chest", "undersuit.camo.grey", reg); err == nil {
		t.Fatal("an undersuit went on the chest slot")
	}
	full := &store.Player{Inventory: make([]store.Stack, reg.InvSlots)}
	if IssueUndersuit(full, reg); len(full.Inventory) != reg.InvSlots || len(full.Equipped) != 0 {
		t.Fatal("a full bag was issued one")
	}
}
