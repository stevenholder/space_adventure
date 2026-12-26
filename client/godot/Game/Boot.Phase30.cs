// Phase 30 rig panels (armor that matters): -uiPanel tokens for the
// gallery shots, kept out of Rig.cs. Boot.OpenUiPanel's default case lands
// here.
//
//   -uiPanel repair         the workbench on its REPAIR tab (bench id 0: a
//                           press is refused, the panel is for the shot)
//   -uiPanel repairdemo     the same, after wearing the first armor instance
//                           in the bag down to 40 % LOCALLY (display only:
//                           the server's copy is untouched)
//   -uiPanel cargo          hold F's panel on the nearest ship or rover
//   -uiPanel itemtip=<slot> that worn slot's item tooltip, pinned mid-screen

using Godot;
using SpaceAdventure.Net;

namespace SpaceAdventure.Game
{
    public partial class Boot
    {
        private Control _rigTip;

        private bool OpenPhase30Panel(string name)
        {
            switch (name)
            {
                case "repair":
                case "repairdemo":
                    if (name == "repairdemo")
                        foreach (ItemStack st in _character.Inventory ?? System.Array.Empty<ItemStack>())
                            if (st.IsInstance && _character.Defs.Item(st.item)?.Repair != null && _character.Defs.Item(st.item)?.Armor != null)
                            {
                                st.dur = st.dur_max * 2 / 5;
                                break;
                            }
                    _benchView.Bench = 0;
                    _benchView.Station = "bench";
                    _benchView.RepairTab = true;
                    _benchView.Show(true);
                    return true;
                case "cargo":
                {
                    EntityView best = null;
                    float bestD = float.MaxValue;
                    foreach (EntityView v in _views.All)
                    {
                        if (v.Root == null || (v.Type != EntityType.Ship && v.Type != EntityType.Vehicle)) continue;
                        float d = v.Root.GlobalPosition.DistanceTo(Frame.Draw(_predictor.State.Pos));
                        if (d < bestD) { bestD = d; best = v; }
                    }
                    if (best == null) { GD.Print("ui: cargo: no vehicle in view"); return true; }
                    _chestView.OpenOn(best.Id, CargoOf(best));
                    _net.Send(Interaction.InventoryCmd(NextCmdSeq()));
                    GD.Print($"ui: cargo on {best.Id} ({best.Type}) at {bestD:0.0} m, hold {CargoOf(best)} kg");
                    return true;
                }
            }
            if (name.StartsWith("itemtip="))
            {
                string slot = name.Substring("itemtip=".Length);
                if (!_character.EquippedInst.TryGetValue(slot, out ItemStack inst)) { GD.Print($"ui: itemtip: nothing in {slot}"); return true; }
                var cell = new UI.ItemSlot { Defs = _character.Defs, Icons = _icons, Static = true };
                cell.Set(inst);
                _rigTip?.QueueFree();
                _rigTip = cell._MakeCustomTooltip(" ");
                var frame = new PanelContainer();
                frame.AddChild(_rigTip);
                _rigTip = frame;
                _ui.Root.AddChild(frame);
                frame.Position = new Vector2(1180, 260);
                GD.Print($"ui: itemtip {slot} = {inst.item}");
                return true;
            }
            return OpenGapsPanel(name); // Boot.Gaps.cs
        }

        /// <summary>-selftest: the gear event parses, the display arithmetic matches sim/armor.go, the repair cost rounds up.</summary>
        private static void GearChecks(System.Action<string, bool> Check)
        {
            GearState g = GearState.Parse("{\"kg\":61.5,\"cap\":40,\"load\":2,\"sprint\":0.88,\"heaviest\":\"heavy\"," +
                "\"zones\":{\"torso\":{\"class\":5,\"resist\":{\"kinetic\":0.45},\"item\":\"armor.suit.bulwark\",\"uid\":7,\"slot\":\"chest\"}}}");
            Check("gear: the event parses (kg, cap, load, sprint, torso class 5)", g != null && g.Kg == 61.5 && g.Cap == 40 && g.Load == 2
                && g.Sprint == 0.88 && g.Zone("torso").Class == 5 && g.Zone("torso").Resist["kinetic"] == 0.45 && g.Zone("torso").Uid == 7);
            Check("gear: an unguarded zone reads class 0", g != null && g.Zone("head").Class == 0);
            Check("gear: junk does not throw", GearState.Parse("{nope") == null);
            Check("armor: full wear factor down to half durability", UI.ArmorRules.Wear(new ItemStack { uid = 1, dur = 50, dur_max = 100 }) == 1);
            Check("armor: wear factor half at 0", System.Math.Abs(UI.ArmorRules.Wear(new ItemStack { uid = 1, dur = 0, dur_max = 100 }) - 0.5) < 1e-9);
            Check("armor: wear factor 0.75 at a quarter", System.Math.Abs(UI.ArmorRules.Wear(new ItemStack { uid = 1, dur = 25, dur_max = 100 }) - 0.75) < 1e-9);
            Check("armor: quality 100 is x1.15", System.Math.Abs(UI.ArmorRules.Quality(100) - 1.15) < 1e-9);
            var def = new ItemDef { Repair = new ItemQtyDef { Item = "mat.plate.steel", Qty = 4 } };
            var (mat, qty) = UI.BenchView.RepairCost(def, new ItemStack { uid = 1, dur = 50, dur_max = 100 });
            Check("repair: half worn costs ceil(4 x 0.5) = 2 plate", mat == "mat.plate.steel" && qty == 2);
            Check("repair: a sliver of wear still costs 1", UI.BenchView.RepairCost(def, new ItemStack { uid = 1, dur = 99, dur_max = 100 }).Qty == 1);
            Check("repair: a full item costs nothing", UI.BenchView.RepairCost(def, new ItemStack { uid = 1, dur = 100, dur_max = 100 }).Qty == 0);            ArmorAttachChecks(Check); // gap fixes, Boot.Gaps.cs
            ShuttleBody.Checks(Check); // Shuttle.cs
            CargoBody.Checks(Check); // Cargo.cs
            LotPallet.Checks(Check);
            ScoutBody.Checks(Check); // Scout.cs
        }
    }
}
