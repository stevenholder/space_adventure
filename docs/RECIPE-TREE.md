# The recipe tree (GENERATED)

Written by `tools/gen_recipes.py` from `server/data/items.json` + `server/data/craft.json`; `--check` fails when it is stale. Do not edit. Rules: docs/GDD.md "The production chain".

## Refined (11)

| Output | Qty | Station | Skill | Lvl | s | Inputs |
|---|---|---|---|---|---|---|
| Sorted Parts (`mat.parts`) | 1 | hand | smithing | 1 | 1 | Scrap ×3 |
| Leather (`mat.leather`) | 1 | hand | scavenging | 1 | 2 | Hide ×2 |
| Iron Ingot (`mat.ingot.iron`) | 1 | forge | smithing | 1 | 3 | Iron Ore ×2 |
| Copper Ingot (`mat.ingot.copper`) | 1 | forge | smithing | 1 | 4 | Copper Ore ×2 |
| Wiring (`mat.wiring`) | 2 | forge | smithing | 1 | 3 | Copper Ingot ×1 |
| Steel (`mat.steel`) | 1 | forge | smithing | 1 | 4 | Iron Ingot ×1, Carbon ×1 |
| Glass (`mat.glass`) | 1 | forge | chemistry | 1 | 3 | Silica Sand ×2 |
| Polymer (`mat.polymer`) | 2 | forge | chemistry | 1 | 4 | Resin ×2, Sulfur ×1 |
| Cell Powder (`mat.powder`) | 2 | forge | chemistry | 1 | 3 | Sulfur ×1, Carbon ×1 |
| Coolant (`mat.coolant`) | 1 | forge | chemistry | 1 | 3 | Ice ×2 |
| Focus Crystal (`mat.focus`) | 1 | forge | chemistry | 1 | 4 | Crystal ×2 |

## Part (12)

| Output | Qty | Station | Skill | Lvl | s | Inputs |
|---|---|---|---|---|---|---|
| Steel Plate (`mat.plate.steel`) | 1 | forge | smithing | 1 | 3 | Steel ×1 |
| Blade Blank (`mat.blade`) | 1 | forge | smithing | 1 | 4 | Steel ×2 |
| Iron Rod (`mat.rod`) | 2 | forge | smithing | 1 | 2 | Iron Ingot ×1 |
| Gear (`mat.gear`) | 2 | forge | smithing | 1 | 3 | Steel ×1 |
| Spring (`mat.spring`) | 2 | forge | smithing | 1 | 2 | Iron Ingot ×1 |
| Cooled Tube (`mat.tube`) | 2 | forge | smithing | 1 | 3 | Steel ×1, Coolant ×1 |
| Lens (`mat.lens`) | 1 | bench | chemistry | 1 | 3 | Glass ×1, Focus Crystal ×1 |
| Circuit (`mat.circuit`) | 1 | bench | engineering | 1 | 4 | Wiring ×2, Polymer ×1 |
| Power Cell (`mat.powercell`) | 1 | bench | chemistry | 1 | 4 | Cell Powder ×2, Copper Ingot ×1 |
| Casing (`mat.casing`) | 1 | bench | chemistry | 1 | 3 | Polymer ×1, Sorted Parts ×1 |
| Strap (`mat.strap`) | 2 | bench | chemistry | 1 | 2 | Leather ×1 |
| Fabric Weave (`mat.weave`) | 1 | bench | chemistry | 1 | 3 | Polymer ×1, Leather ×1 |

## Component (26)

| Output | Qty | Station | Skill | Lvl | s | Inputs |
|---|---|---|---|---|---|---|
| Power Core (`mat.core`) | 1 | bench | engineering | 5 | 10 | Power Cell ×2, Cooled Tube ×1, Circuit ×1 |
| Receiver (`comp.receiver`) | 1 | bench | engineering | 1 | 5 | Steel Plate ×1, Gear ×1, Spring ×1 |
| Barrel (`comp.barrel`) | 1 | bench | engineering | 1 | 5 | Cooled Tube ×1, Iron Rod ×1 |
| Stock (`comp.stock`) | 1 | bench | engineering | 1 | 5 | Casing ×1, Iron Rod ×1 |
| Grip Frame (`comp.grip`) | 1 | bench | engineering | 1 | 5 | Casing ×1, Spring ×1 |
| Emitter (`comp.emitter`) | 1 | bench | engineering | 1 | 6 | Lens ×1, Power Cell ×1, Circuit ×1 |
| Magazine Body (`comp.magazine`) | 1 | bench | engineering | 1 | 5 | Steel Plate ×1, Spring ×1 |
| Honed Edge (`comp.edge`) | 1 | bench | engineering | 1 | 5 | Blade Blank ×1, Strap ×1 |
| Armor Plating (`comp.plating`) | 1 | bench | engineering | 1 | 5 | Steel Plate ×2, Strap ×1 |
| Padding (`comp.padding`) | 1 | bench | engineering | 1 | 5 | Fabric Weave ×2 |
| Harness (`comp.harness`) | 1 | bench | engineering | 1 | 5 | Strap ×2, Iron Rod ×1 |
| Visor (`comp.visor`) | 1 | bench | engineering | 1 | 5 | Lens ×1, Casing ×1 |
| Drill Head (`comp.drillhead`) | 1 | bench | engineering | 1 | 5 | Blade Blank ×1, Gear ×1 |
| Motor (`comp.motor`) | 1 | bench | engineering | 1 | 5 | Gear ×2, Spring ×1 |
| Cargo Rack (requires vehicles 3) (`comp.rack`) | 1 | bench | engineering | 3 | 10 | Iron Rod ×3, Steel Plate ×2 |
| Load Suspension (requires vehicles 10) (`comp.suspension`) | 1 | bench | engineering | 3 | 10 | Spring ×4, Gear ×2, Iron Rod ×2 |
| Freight Bay (requires shipbuilding 3) (`comp.bay`) | 1 | bench | engineering | 3 | 10 | Steel Plate ×4, Casing ×3 |
| Cargo Controller (requires shipbuilding 10) (`comp.controller`) | 1 | bench | engineering | 3 | 10 | Circuit ×4, Power Cell ×2, Lens ×1 |
| Chassis (`comp.chassis`) | 1 | bench | engineering | 1 | 8 | Iron Rod ×4, Steel Plate ×2 |
| Hull Section (`comp.hull`) | 1 | bench | engineering | 1 | 8 | Steel Plate ×4, Casing ×2 |
| Engine (`comp.engine`) | 1 | bench | engineering | 3 | 8 | Cooled Tube ×2, Gear ×2, Power Cell ×1 |
| Avionics (`comp.avionics`) | 1 | bench | engineering | 3 | 8 | Circuit ×2, Lens ×1 |
| Wheel Set (`comp.wheels`) | 1 | bench | engineering | 1 | 6 | Iron Rod ×2, Casing ×2 |
| Frame (`comp.frame`) | 1 | bench | engineering | 1 | 5 | Iron Rod ×4, Steel Plate ×1 |
| Panel (`comp.panel`) | 1 | bench | engineering | 1 | 5 | Steel Plate ×2, Casing ×1 |
| Machine Core (`comp.machinecore`) | 1 | bench | engineering | 3 | 8 | Gear ×2, Circuit ×1 |

## Final (92)

| Output | Qty | Station | Skill | Lvl | s | Inputs |
|---|---|---|---|---|---|---|
| Pulse Rifle (`weapon.pulse`) | 1 | assembler | engineering | 5 | 30 | Receiver ×1, Barrel ×1, Stock ×1, Grip Frame ×1, Emitter ×1 |
| Pulse Rifle (Dune) (`weapon.pulse`.dune) | 1 | assembler | engineering | 10 | 40 | Receiver ×2, Barrel ×2, Stock ×2, Grip Frame ×2, Emitter ×2, Power Core ×1 |
| Scrap SMG (`weapon.smg`) | 1 | bench | engineering | 3 | 20 | Receiver ×1, Barrel ×1, Stock ×1, Grip Frame ×1, Emitter ×1 |
| Scrap SMG (Frost) (`weapon.smg`.frost) | 1 | assembler | engineering | 5 | 30 | Receiver ×1, Barrel ×1, Stock ×1, Grip Frame ×1, Emitter ×1 |
| Longshot DMR (`weapon.dmr`) | 1 | assembler | engineering | 10 | 40 | Receiver ×2, Barrel ×2, Stock ×2, Grip Frame ×2, Emitter ×2, Power Core ×1 |
| Pocket Pulser (`weapon.sidearm`) | 1 | bench | engineering | 1 | 8 | Receiver ×1, Barrel ×1, Grip Frame ×1, Magazine Body ×1 |
| Shiv (`melee.dagger`) | 1 | bench | engineering | 1 | 6 | Honed Edge ×1, Grip Frame ×1 |
| Cutlass (`melee.sword`) | 1 | bench | engineering | 3 | 12 | Honed Edge ×1, Grip Frame ×1 |
| Hatchet (`melee.axe`) | 1 | bench | engineering | 3 | 12 | Honed Edge ×1, Grip Frame ×1 |
| Greatsword (`melee.greatsword`) | 1 | assembler | engineering | 5 | 24 | Honed Edge ×2, Grip Frame ×1 |
| Cleaver (`melee.greataxe`) | 1 | assembler | engineering | 5 | 24 | Honed Edge ×2, Grip Frame ×1 |
| Maul (`melee.hammer`) | 1 | assembler | engineering | 10 | 32 | Honed Edge ×4, Grip Frame ×2, Power Core ×1 |
| Frag Grenade (`throw.frag`) | 5 | hand | chemistry | 3 | 4 | Casing ×1, Cell Powder ×1 |
| Firebomb Flask (`throw.fire`) | 5 | hand | chemistry | 1 | 2 | Casing ×1, Cell Powder ×1 |
| Acid Vial (`throw.acid`) | 5 | hand | chemistry | 5 | 6 | Casing ×1, Cell Powder ×1, Sulfur ×2 |
| Healing Draught (`consumable.potion.heal`) | 2 | hand | chemistry | 1 | 3 | Coolant ×1, Resin ×1 |
| Energy Cell (`ammo.cell`) | 30 | hand | chemistry | 1 | 2 | Cell Powder ×1, Sorted Parts ×1 |
| Scout Helmet (`armor.helmet.scout`) | 1 | bench | engineering | 1 | 6 | Armor Plating ×1, Padding ×1, Visor ×1 |
| Scout Suit (`armor.suit.scout`) | 1 | bench | engineering | 3 | 16 | Armor Plating ×2, Padding ×1, Harness ×1 |
| Scout Leggings (`armor.legs.scout`) | 1 | bench | engineering | 1 | 8 | Armor Plating ×2, Padding ×1, Harness ×1 |
| Scout Gloves (`armor.gloves.scout`) | 1 | bench | engineering | 1 | 5 | Armor Plating ×1, Padding ×1 |
| Scout Boots (`armor.boots.scout`) | 1 | bench | engineering | 1 | 5 | Armor Plating ×1, Padding ×1 |
| Scout Pack (`pack.scout`) | 1 | bench | engineering | 3 | 12 | Harness ×1, Padding ×1 |
| Grey Digital Undersuit (`undersuit.camo.grey`) | 1 | bench | engineering | 1 | 5 | Padding ×1 |
| Compact Digital Undersuit (`undersuit.camo.compact`) | 1 | bench | engineering | 3 | 10 | Padding ×1 |
| League Digital Undersuit (`undersuit.camo.league`) | 1 | bench | engineering | 3 | 10 | Padding ×1 |
| Assembly Digital Undersuit (`undersuit.camo.assembly`) | 1 | bench | engineering | 3 | 10 | Padding ×1 |
| Dune Digital Undersuit (`undersuit.camo.dune`) | 1 | bench | engineering | 1 | 5 | Padding ×1 |
| Tiger Stripe Undersuit (`undersuit.tiger`) | 1 | bench | engineering | 1 | 5 | Padding ×1 |
| Carbon Undersuit (`undersuit.carbon`) | 1 | bench | engineering | 3 | 10 | Padding ×1 |
| Flight Undersuit (`undersuit.flight`) | 1 | bench | engineering | 1 | 5 | Padding ×1 |
| Thermal Undersuit (`undersuit.thermal`) | 1 | bench | engineering | 1 | 5 | Padding ×1 |
| Rabbit's Foot (`charm.rabbit`) | 1 | assembler | engineering | 5 | 18 | Visor ×1, Padding ×1 |
| Hand Drill (`tool.drill`) | 1 | bench | engineering | 1 | 8 | Drill Head ×1, Motor ×1 |
| Plasma Cutter (`tool.cutter`) | 1 | bench | engineering | 1 | 8 | Honed Edge ×1, Motor ×1 |
| Drill Mk II (`tool.drill.mk2`) | 1 | bench | engineering | 3 | 16 | Drill Head ×1, Motor ×1, Hand Drill ×1 |
| Breach Kit (`tool.breach`) | 1 | bench | engineering | 10 | 16 | Drill Head ×1, Motor ×1, Avionics ×1 |
| Crude Drill (`tool.drill.crude`) | 1 | hand | smithing | 1 | 6 | Scrap ×4, Sorted Parts ×2 |
| Field SMG (requires gunsmith 3) (`weapon.smg.field`) | 1 | assembler | engineering | 3 | 30 | Receiver ×2, Barrel ×1, Stock ×1, Grip Frame ×1, Emitter ×1 |
| Field Pulse Rifle (requires gunsmith 10) (`weapon.pulse.field`) | 1 | assembler | engineering | 3 | 30 | Receiver ×2, Barrel ×1, Stock ×1, Grip Frame ×1, Emitter ×1 |
| Iron Chest Plate (`armor.plate.iron`) | 1 | assembler | engineering | 5 | 24 | Armor Plating ×2, Padding ×1, Harness ×1 |
| Bulwark Helm (`armor.helmet.bulwark`) | 1 | assembler | engineering | 5 | 18 | Armor Plating ×1, Padding ×1, Visor ×1 |
| Bulwark Plate (`armor.suit.bulwark`) | 1 | assembler | engineering | 10 | 32 | Armor Plating ×4, Padding ×2, Harness ×2, Power Core ×1 |
| Bulwark Greaves (`armor.legs.bulwark`) | 1 | assembler | engineering | 5 | 24 | Armor Plating ×2, Padding ×1, Harness ×1 |
| Bulwark Gauntlets (`armor.gloves.bulwark`) | 1 | assembler | engineering | 5 | 15 | Armor Plating ×1, Padding ×1 |
| Bulwark Sabatons (`armor.boots.bulwark`) | 1 | assembler | engineering | 5 | 15 | Armor Plating ×1, Padding ×1 |
| Raider Skullcap (`armor.helmet.raider`) | 1 | bench | engineering | 3 | 12 | Armor Plating ×1, Padding ×1, Visor ×1 |
| Raider Harness (`armor.suit.raider`) | 1 | bench | engineering | 3 | 16 | Armor Plating ×2, Padding ×1, Harness ×1 |
| Raider Legguards (`armor.legs.raider`) | 1 | bench | engineering | 3 | 16 | Armor Plating ×2, Padding ×1, Harness ×1 |
| Medkit (`consumable.medkit`) | 2 | hand | chemistry | 1 | 3 | Fabric Weave ×1, Coolant ×1 |
| Combat Stim (`consumable.stim`) | 2 | hand | chemistry | 3 | 6 | Fabric Weave ×1, Coolant ×1 |
| Ore Scanner (`gadget.scanner`) | 1 | assembler | engineering | 5 | 30 | Avionics ×1, Emitter ×1 |
| Long Barrel (`mod.barrel`) | 1 | assembler | engineering | 5 | 30 | Emitter ×1, Magazine Body ×1 |
| Extended Magazine (`mod.mag`) | 1 | assembler | engineering | 5 | 30 | Emitter ×1, Magazine Body ×1 |
| Overcharged Coil (`mod.coil`) | 1 | assembler | engineering | 10 | 40 | Emitter ×2, Magazine Body ×2, Power Core ×1 |
| Reflex Sight (`att.optic.reflex`) | 1 | bench | engineering | 3 | 16 | Visor ×1, Emitter ×1 |
| 4x Scope (`att.optic.scope4`) | 1 | assembler | engineering | 5 | 30 | Visor ×2, Barrel ×1 |
| Suppressor (`att.muzzle.suppressor`) | 1 | assembler | engineering | 5 | 24 | Barrel ×1, Padding ×1 |
| Compensator (`att.muzzle.comp`) | 1 | bench | engineering | 3 | 12 | Barrel ×1, Armor Plating ×1 |
| Vertical Grip (`att.under.grip`) | 1 | bench | engineering | 1 | 6 | Grip Frame ×1, Padding ×1 |
| Laser Module (`att.under.laser`) | 1 | bench | engineering | 3 | 16 | Emitter ×1, Grip Frame ×1 |
| Extended Magazine (`att.mag.ext`) | 1 | bench | engineering | 3 | 12 | Magazine Body ×2 |
| Quick Magazine (`att.mag.quick`) | 1 | bench | engineering | 3 | 12 | Magazine Body ×1, Grip Frame ×1 |
| AP Cell (`ammo.cell.ap`) | 20 | hand | chemistry | 3 | 4 | Power Cell ×1, Steel ×1 |
| Hollow Cell (`ammo.cell.hp`) | 20 | hand | chemistry | 3 | 4 | Power Cell ×1, Polymer ×1 |
| Field Workbench (`structure.fieldbench`) | 1 | hand | construction | 1 | 5 | Scrap ×6 |
| Kiln (`structure.kiln`) | 1 | bench | construction | 1 | 8 | Scrap ×8 |
| Workbench (`structure.bench`) | 1 | hand | construction | 1 | 10 | Frame ×1, Panel ×1 |
| Forge (`structure.forge`) | 1 | bench | construction | 3 | 15 | Frame ×1, Panel ×2 |
| Chest (`structure.chest`) | 1 | bench | construction | 1 | 8 | Panel ×2 |
| Smelter (`structure.smelter`) | 1 | bench | construction | 2 | 20 | Frame ×1, Panel ×1, Machine Core ×1 |
| Fabricator (`structure.fabricator`) | 1 | bench | construction | 3 | 20 | Frame ×1, Panel ×1, Machine Core ×1 |
| Assembler (`structure.assembler`) | 1 | bench | construction | 5 | 25 | Frame ×2, Panel ×2, Machine Core ×1 |
| Chem Plant (`structure.chemplant`) | 1 | bench | construction | 3 | 20 | Frame ×1, Panel ×1, Machine Core ×1 |
| Dock Site (`site.dock`) | 1 | bench | construction | 10 | 30 | Frame ×4, Panel ×4 |
| Rover (`vehicle.rover`) | 1 | dock | construction | 5 | 30 | Chassis ×1, Wheel Set ×1, Engine ×1 |
| Scout Ship (`ship.v1`) | 1 | dock | construction | 10 | 60 | Hull Section ×4, Engine ×2, Power Core ×1, Avionics ×1 |
| Freight Rover (`vehicle.hauler`) | 1 | dock | construction | 1 | 40 | Chassis ×1, Wheel Set ×1, Engine ×1, Cargo Rack ×1 |
| Heavy Rover (`vehicle.heavy`) | 1 | dock | construction | 1 | 40 | Chassis ×1, Wheel Set ×1, Engine ×1, Cargo Rack ×1, Load Suspension ×1 |
| Freight Scout (`ship.hauler`) | 1 | dock | construction | 1 | 75 | Hull Section ×4, Engine ×2, Power Core ×1, Avionics ×1, Freight Bay ×1 |
| Heavy Freighter (`ship.heavy`) | 1 | dock | construction | 1 | 75 | Hull Section ×4, Engine ×2, Power Core ×1, Avionics ×1, Freight Bay ×1, Cargo Controller ×1 |
| Buggy (`vehicle.buggy.neutral`) | 1 | dock | construction | 3 | 20 | Chassis ×1, Wheel Set ×1, Motor ×1 |
| Rivet Buggy (`vehicle.buggy.rivet`) | 1 | dock | construction | 3 | 20 | Chassis ×1, Wheel Set ×1, Motor ×1 |
| Lumen Buggy (`vehicle.buggy.lumen`) | 1 | dock | construction | 3 | 20 | Chassis ×1, Wheel Set ×1, Motor ×1 |
| Switchback Buggy (`vehicle.buggy.switchback`) | 1 | dock | construction | 3 | 20 | Chassis ×1, Wheel Set ×1, Motor ×1 |
| Utility Rover (`vehicle.utility.neutral`) | 1 | dock | construction | 5 | 30 | Chassis ×1, Wheel Set ×1, Engine ×1, Panel ×2 |
| Rivet Utility Rover (`vehicle.utility.rivet`) | 1 | dock | construction | 5 | 30 | Chassis ×1, Wheel Set ×1, Engine ×1, Panel ×2 |
| Lumen Utility Rover (`vehicle.utility.lumen`) | 1 | dock | construction | 5 | 30 | Chassis ×1, Wheel Set ×1, Engine ×1, Panel ×2 |
| Switchback Utility Rover (`vehicle.utility.switchback`) | 1 | dock | construction | 5 | 30 | Chassis ×1, Wheel Set ×1, Engine ×1, Panel ×2 |
| Rivet Scout (`ship.scout.rivet`) | 1 | dock | construction | 10 | 60 | Hull Section ×4, Engine ×2, Power Core ×1, Avionics ×1 |
| Lumen Scout (`ship.scout.lumen`) | 1 | dock | construction | 10 | 60 | Hull Section ×4, Engine ×2, Power Core ×1, Avionics ×1 |
| Switchback Scout (`ship.scout.switchback`) | 1 | dock | construction | 10 | 60 | Hull Section ×4, Engine ×2, Power Core ×1, Avionics ×1 |

## Raw bill per final (one unit, fractional where a recipe makes several)

| Final | Raws |
|---|---|
| Pulse Rifle | Iron Ore 8, Scrap 6, Copper Ore 4, Carbon 3, Resin 3, Sulfur 2.5, Silica Sand 2, Crystal 2, Ice 1 |
| Scrap SMG | Iron Ore 8, Scrap 6, Copper Ore 4, Carbon 3, Resin 3, Sulfur 2.5, Silica Sand 2, Crystal 2, Ice 1 |
| Longshot DMR | Iron Ore 17, Copper Ore 14, Scrap 12, Carbon 8.5, Sulfur 7.5, Resin 7, Silica Sand 4, Crystal 4, Ice 3 |
| Pocket Pulser | Iron Ore 10, Carbon 3, Scrap 3, Ice 1, Resin 1, Sulfur 0.5 |
| Shiv | Iron Ore 5, Scrap 3, Carbon 2, Hide 1, Resin 1, Sulfur 0.5 |
| Cutlass | Iron Ore 5, Scrap 3, Carbon 2, Hide 1, Resin 1, Sulfur 0.5 |
| Hatchet | Iron Ore 5, Scrap 3, Carbon 2, Hide 1, Resin 1, Sulfur 0.5 |
| Greatsword | Iron Ore 9, Carbon 4, Scrap 3, Hide 2, Resin 1, Sulfur 0.5 |
| Cleaver | Iron Ore 9, Carbon 4, Scrap 3, Hide 2, Resin 1, Sulfur 0.5 |
| Maul | Iron Ore 19, Carbon 10.5, Scrap 6, Copper Ore 6, Hide 4, Sulfur 3.5, Resin 3, Ice 1 |
| Frag Grenade | Scrap 3, Resin 1, Sulfur 1, Carbon 0.5 |
| Firebomb Flask | Scrap 3, Resin 1, Sulfur 1, Carbon 0.5 |
| Acid Vial | Sulfur 3, Scrap 3, Resin 1, Carbon 0.5 |
| Healing Draught | Ice 2, Resin 1 |
| Energy Cell | Scrap 3, Sulfur 0.5, Carbon 0.5 |
| Scout Helmet | Hide 5, Iron Ore 4, Resin 3, Scrap 3, Carbon 2, Silica Sand 2, Crystal 2, Sulfur 1.5 |
| Scout Suit | Iron Ore 9, Hide 8, Carbon 4, Resin 2, Sulfur 1 |
| Scout Leggings | Iron Ore 9, Hide 8, Carbon 4, Resin 2, Sulfur 1 |
| Scout Gloves | Hide 5, Iron Ore 4, Carbon 2, Resin 2, Sulfur 1 |
| Scout Boots | Hide 5, Iron Ore 4, Carbon 2, Resin 2, Sulfur 1 |
| Scout Pack | Hide 6, Resin 2, Iron Ore 1, Sulfur 1 |
| Grey Digital Undersuit | Hide 4, Resin 2, Sulfur 1 |
| Compact Digital Undersuit | Hide 4, Resin 2, Sulfur 1 |
| League Digital Undersuit | Hide 4, Resin 2, Sulfur 1 |
| Assembly Digital Undersuit | Hide 4, Resin 2, Sulfur 1 |
| Dune Digital Undersuit | Hide 4, Resin 2, Sulfur 1 |
| Tiger Stripe Undersuit | Hide 4, Resin 2, Sulfur 1 |
| Carbon Undersuit | Hide 4, Resin 2, Sulfur 1 |
| Flight Undersuit | Hide 4, Resin 2, Sulfur 1 |
| Thermal Undersuit | Hide 4, Resin 2, Sulfur 1 |
| Rabbit's Foot | Hide 4, Resin 3, Scrap 3, Silica Sand 2, Crystal 2, Sulfur 1.5 |
| Hand Drill | Iron Ore 8, Carbon 3.5 |
| Plasma Cutter | Iron Ore 7, Carbon 3, Hide 1 |
| Drill Mk II | Iron Ore 16, Carbon 7 |
| Breach Kit | Iron Ore 8, Copper Ore 4, Carbon 3.5, Resin 2, Silica Sand 2, Crystal 2, Sulfur 1 |
| Crude Drill | Scrap 10 |
| Field SMG | Iron Ore 12, Scrap 6, Carbon 4.5, Copper Ore 4, Resin 3, Sulfur 2.5, Silica Sand 2, Crystal 2, Ice 1 |
| Field Pulse Rifle | Iron Ore 12, Scrap 6, Carbon 4.5, Copper Ore 4, Resin 3, Sulfur 2.5, Silica Sand 2, Crystal 2, Ice 1 |
| Iron Chest Plate | Iron Ore 9, Hide 8, Carbon 4, Resin 2, Sulfur 1 |
| Bulwark Helm | Hide 5, Iron Ore 4, Resin 3, Scrap 3, Carbon 2, Silica Sand 2, Crystal 2, Sulfur 1.5 |
| Bulwark Plate | Iron Ore 19, Hide 16, Carbon 10.5, Copper Ore 6, Resin 5, Sulfur 4.5, Ice 1 |
| Bulwark Greaves | Iron Ore 9, Hide 8, Carbon 4, Resin 2, Sulfur 1 |
| Bulwark Gauntlets | Hide 5, Iron Ore 4, Carbon 2, Resin 2, Sulfur 1 |
| Bulwark Sabatons | Hide 5, Iron Ore 4, Carbon 2, Resin 2, Sulfur 1 |
| Raider Skullcap | Hide 5, Iron Ore 4, Resin 3, Scrap 3, Carbon 2, Silica Sand 2, Crystal 2, Sulfur 1.5 |
| Raider Harness | Iron Ore 9, Hide 8, Carbon 4, Resin 2, Sulfur 1 |
| Raider Legguards | Iron Ore 9, Hide 8, Carbon 4, Resin 2, Sulfur 1 |
| Medkit | Hide 2, Ice 2, Resin 1, Sulfur 0.5 |
| Combat Stim | Hide 2, Ice 2, Resin 1, Sulfur 0.5 |
| Ore Scanner | Copper Ore 8, Silica Sand 4, Crystal 4, Resin 3, Sulfur 2.5, Carbon 1 |
| Long Barrel | Copper Ore 4, Iron Ore 3, Silica Sand 2, Crystal 2, Carbon 2, Sulfur 1.5, Resin 1 |
| Extended Magazine | Copper Ore 4, Iron Ore 3, Silica Sand 2, Crystal 2, Carbon 2, Sulfur 1.5, Resin 1 |
| Overcharged Coil | Copper Ore 14, Iron Ore 7, Carbon 6.5, Sulfur 5.5, Silica Sand 4, Crystal 4, Resin 3, Ice 1 |
| Reflex Sight | Silica Sand 4, Crystal 4, Copper Ore 4, Scrap 3, Resin 2, Sulfur 2, Carbon 1 |
| 4x Scope | Scrap 6, Silica Sand 4, Crystal 4, Resin 2, Iron Ore 2, Sulfur 1, Ice 1, Carbon 0.5 |
| Suppressor | Hide 4, Iron Ore 2, Resin 2, Ice 1, Sulfur 1, Carbon 0.5 |
| Compensator | Iron Ore 6, Carbon 2.5, Ice 1, Hide 1 |
| Vertical Grip | Hide 4, Resin 3, Scrap 3, Sulfur 1.5, Iron Ore 1 |
| Laser Module | Copper Ore 4, Scrap 3, Silica Sand 2, Crystal 2, Sulfur 2, Resin 2, Carbon 1, Iron Ore 1 |
| Extended Magazine | Iron Ore 6, Carbon 2 |
| Quick Magazine | Iron Ore 4, Scrap 3, Carbon 1, Resin 1, Sulfur 0.5 |
| AP Cell | Carbon 2, Copper Ore 2, Iron Ore 2, Sulfur 1 |
| Hollow Cell | Copper Ore 2, Sulfur 1.5, Carbon 1, Resin 1 |
| Field Workbench | Scrap 6 |
| Kiln | Scrap 8 |
| Workbench | Iron Ore 10, Carbon 3, Scrap 3, Resin 1, Sulfur 0.5 |
| Forge | Iron Ore 14, Scrap 6, Carbon 5, Resin 2, Sulfur 1 |
| Chest | Iron Ore 8, Scrap 6, Carbon 4, Resin 2, Sulfur 1 |
| Smelter | Iron Ore 12, Carbon 4, Scrap 3, Resin 2, Copper Ore 2, Sulfur 1 |
| Fabricator | Iron Ore 12, Carbon 4, Scrap 3, Resin 2, Copper Ore 2, Sulfur 1 |
| Assembler | Iron Ore 22, Carbon 7, Scrap 6, Resin 3, Copper Ore 2, Sulfur 1.5 |
| Chem Plant | Iron Ore 12, Carbon 4, Scrap 3, Resin 2, Copper Ore 2, Sulfur 1 |
| Dock Site | Iron Ore 40, Carbon 12, Scrap 12, Resin 4, Sulfur 2 |
| Rover | Iron Ore 14, Scrap 6, Carbon 5, Resin 2, Sulfur 2, Ice 2, Copper Ore 2 |
| Scout Ship | Iron Ore 41, Carbon 24.5, Scrap 24, Copper Ore 14, Resin 11, Sulfur 9.5, Ice 5, Silica Sand 2, Crystal 2 |
| Freight Rover | Iron Ore 21, Carbon 7, Scrap 6, Resin 2, Sulfur 2, Ice 2, Copper Ore 2 |
| Heavy Rover | Iron Ore 29, Carbon 8, Scrap 6, Resin 2, Sulfur 2, Ice 2, Copper Ore 2 |
| Freight Scout | Iron Ore 49, Scrap 33, Carbon 28.5, Resin 14, Copper Ore 14, Sulfur 11, Ice 5, Silica Sand 2, Crystal 2 |
| Heavy Freighter | Iron Ore 49, Scrap 33, Carbon 30.5, Copper Ore 26, Resin 18, Sulfur 15, Ice 5, Silica Sand 4, Crystal 4 |
| Buggy | Iron Ore 13, Scrap 6, Carbon 3, Resin 2, Sulfur 1 |
| Rivet Buggy | Iron Ore 13, Scrap 6, Carbon 3, Resin 2, Sulfur 1 |
| Lumen Buggy | Iron Ore 13, Scrap 6, Carbon 3, Resin 2, Sulfur 1 |
| Switchback Buggy | Iron Ore 13, Scrap 6, Carbon 3, Resin 2, Sulfur 1 |
| Utility Rover | Iron Ore 22, Scrap 12, Carbon 9, Resin 4, Sulfur 3, Ice 2, Copper Ore 2 |
| Rivet Utility Rover | Iron Ore 22, Scrap 12, Carbon 9, Resin 4, Sulfur 3, Ice 2, Copper Ore 2 |
| Lumen Utility Rover | Iron Ore 22, Scrap 12, Carbon 9, Resin 4, Sulfur 3, Ice 2, Copper Ore 2 |
| Switchback Utility Rover | Iron Ore 22, Scrap 12, Carbon 9, Resin 4, Sulfur 3, Ice 2, Copper Ore 2 |
| Rivet Scout | Iron Ore 41, Carbon 24.5, Scrap 24, Copper Ore 14, Resin 11, Sulfur 9.5, Ice 5, Silica Sand 2, Crystal 2 |
| Lumen Scout | Iron Ore 41, Carbon 24.5, Scrap 24, Copper Ore 14, Resin 11, Sulfur 9.5, Ice 5, Silica Sand 2, Crystal 2 |
| Switchback Scout | Iron Ore 41, Carbon 24.5, Scrap 24, Copper Ore 14, Resin 11, Sulfur 9.5, Ice 5, Silica Sand 2, Crystal 2 |
