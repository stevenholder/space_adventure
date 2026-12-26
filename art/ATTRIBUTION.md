# Attribution

Where the art came from, and under what licence.

Most models the game ships are our own; since Phase 25 (2026-10-20..23) the
world itself -- the structures, the camp props, the rocks and ore nodes --
is composed from three Quaternius kits, alongside the bodies and the mob
library listed below. Outside sources, all free to use without attribution:

| what | source | licence |
|---|---|---|
| The human base mesh under every body (`tools/bpy/human.py`) | MakeHuman, via the MPFB2 Blender add-on (makehumancommunity.org, extensions.blender.org/add-ons/mpfb) | CC0 |
| The display font, Staatliches (`client/godot/fonts/`) | Google Fonts | SIL Open Font License 1.1 (`OFL.txt` ships beside it) |
| Spike: the `char.ubc` body (Superhero male, its head textures and Hair_Buzzed), worn by `npc.veteran` | Quaternius, Universal Base Characters, Standard (quaternius.com/packs/universalbasecharacters.html; unpacked into gitignored `vendor/ubc`) | CC0 |
| The mob library (`mob.*`, `mobs/`): Ultimate Monsters, Ultimate Modular Men, the Sci-Fi Essentials Kit's enemies, the Modular Sci-Fi MegaKit's aliens (catalog and where each came from: `mobs/mobs.json`, `mobs/CATALOG.md`) | Quaternius (quaternius.com/packs: ultimatemonsters, ultimatemodularcharacters, scifiessentialskit, modularscifimegakit) | CC0 |
| `mob.dungeon.imp`, `mob.dungeon.puglin` | Quaternius, Bestiary - Dungeon Monsters Kit, Standard | Quaternius Asset License v1.0: free for use in games; the assets themselves may not be redistributed |
| The clips on `mob.dungeon.*` (retargeted onto them) | Quaternius, Universal Animation Library, Standard | CC0 |
| World art: every `struct.*` kit role (walls, corners, gates, cover, towers, masts, hab, shack), `prop.dock`, `prop.barrel`, `prop.barrels`, `prop.generator`, `prop.loot.crate`, the dish's pad; composed and re-framed by `tools/bpy/props_vendor.py` (base at y=0, kit materials painted, trim sheets shared in `tex/`, textures capped at 1024) | Quaternius, Modular SciFi MegaKit, Standard (quaternius.com/packs/modularscifimegakit.html; glTF unpacked into gitignored `vendor/scifi-megakit`): `glTF/{Walls,Columns,Platforms,Props}/*` + `Textures/T_Trim_0*` | CC0 |
| `prop.dish` and the masts' dish (`Prop_SatelliteDish`, on the MegaKit's trim sheets) | Quaternius, Sci-Fi Essentials Kit (quaternius.com/packs/scifiessentialskit.html; glTF unpacked into gitignored `vendor/scifi-essentials`) | CC0 |
| `prop.rock.a/b/c` (`Rock_Medium_1/2/3`), `prop.node.ore.iron`, `prop.node.ore.copper`; the `Rocks_Diffuse` / `Rocks_Desert_Diffuse` sheets in `tex/` | Quaternius, Stylized Nature MegaKit, Standard -- the free 68-model tier (quaternius.com/packs/stylizednaturemegakit.html; glTF unpacked into gitignored `vendor/stylized-nature`) | CC0 |
| The frontier's ground sheets (`tex.ground.*`, `tex/ground_*`), made tiles of 1024 by `tools/ground_tex.mjs` | ambientCG (ambientcg.com): Grass004, Ground037, Ground048, Ground067, Ground080, Rock030, Rock051, Gravel023, Snow006, Asphalt025C | CC0 |
| Sluice field pump (`struct.sluice.service`) | Tripo Studio HD v3.1 from a text description, scaled, reduced and retextured at 512 px with `tools/bpy/sluice_service.py` | Tripo Studio output, owner confirmed public redistribution of the reduced pump on 2026-12-26 |
| Lantern lily (`struct.lantern.lily`) | Original generated plant study (`docs/visual/haven/field/lantern.png`), local TRELLIS.2 image-to-3D and Blender reduction with vertex colours (`tools/bpy/lantern_lily.py`) | Space Adventure, CC0 |
| The rover, the personal buggies and the utility rovers (`vehicle.rover.v2`, `vehicle.buggy.*`, `vehicle.utility.*`; `vehicles/`) | Generated in Tripo Studio from our own concept art, then fitted, reduced and given separate wheels in Blender; their steering wheels were cut out for our own cockpit (`tools/cockpit_fit.py`) | Tripo Studio output; redistribution confirmed by the owner (2026-12-24) |

The Nature pack is fetched by hand: the quaternius.com page's Download button
leads to itch.io, where the free (Standard) tier is the one used here. It has
no crystals, so `prop.node.crystal` stays our own (`tools/gen_nodes.py`).

## Sounds

`sfx/*.wav` are cut, layered and levelled by `tools/sfx.py` from these CC0
files, or synthesized there. `sfx/sfx.json` says which sound used which.
Fetched by `tools/fetch_vendor.sh sfx` into gitignored `vendor/sfx`.

| source | what | author | page |
|---|---|---|---|
| `100-CC0-SFX_0` | 100 CC0 SFX | rubberduck | opengameart.org/content/100-cc0-sfx |
| `100-CC0-wood-metal-SFX` | 100 CC0 metal and wood SFX | rubberduck | opengameart.org/content/100-cc0-metal-and-wood-sfx |
| `sfx_100_v2` | 100 CC0 SFX #2 | rubberduck | opengameart.org/content/100-cc0-sfx-2 |
| `25-CC0-bang-sfx` | 25 CC0 bang / firework SFX | rubberduck | opengameart.org/content/25-cc0-bang-firework-sfx |
| `sci-fi-sfx` | 50 CC0 Sci-Fi SFX | rubberduck | opengameart.org/content/50-cc0-sci-fi-sfx |
| `sci-fi_sounds` | Sci-Fi Sounds | Kenney (kenney.nl) | opengameart.org/content/sci-fi-sounds |
| `kenney_interfaceSounds` | Interface Sounds | Kenney (kenney.nl) | opengameart.org/content/interface-sounds |
| `workshop` | 68 Workshop Sounds, recorded in the author's garage; credit appreciated | bart | opengameart.org/content/68-workshop-sounds |
| `metal_steps_48k24b` | Metal footsteps on concrete | Thimras | opengameart.org/content/metal-footsteps-on-concrete |
| `qubodup-edev.flac` | Electronic Device Loop | qubodup | opengameart.org/content/electronic-device-loop |
| `22_Pistol.wav` | Gunshots | kurt | opengameart.org/content/gunshots |

Two packs were left out on purpose. OpenGameArt's "Gunshot sounds" page says
CC0 but the licence file inside the archive says CC BY 3.0. The Sonniss GDC
bundles reportedly may not be redistributed as files, and this repository
is public.

## Generators

| assets | generator |
|---|---|
| `char.player`, `npc.*` | `tools/bpy/human.py` (Blender, headless) |
| `armor.*`, `pack.scout` | `tools/bpy/armor.py` with `armor_kit.py`, `armor_fit.py`, `armor_scout.py`, `armor_bulwark.py`, `armor_raider.py` (geometry and painted sheets); icons `armor_icon.py` |
| `weapon.*` except `weapon.sidearm` | `tools/bpy/guns.py` |
| `mat.*`, the twenty made there | `tools/bpy/materials.py` |
| `prop.component.*` (`comp.*` items) | `tools/bpy/components.py`, from the same parts kit as the guns |
| `weapon.sidearm` | Tripo Studio output, generated for this game; baked by `tools/bpy/pulser.py` |
| `melee.*` | `tools/bpy/melee.py` |
| `tool.*` | `tools/bpy/tools.py` |
| `prop.node.crystal`, `prop.wreck` | `tools/gen_nodes.py` |
| From the kits: `struct.*` (the 14 kit roles), `prop.dock`, `prop.rock.*`, `prop.barrel(s)`, `prop.generator`, `prop.dish`, `prop.loot.crate`, `prop.node.ore.*` | `tools/bpy/props_vendor.py` + `tools/props_vendor.mjs` (`npm run props:vendor`) |
| `prop.bones` | `tools/gen_props.py` |
| `prop.bench`, `prop.forge`, `prop.smelter`, `prop.fabricator`, `prop.assembler`, `prop.chemplant`, `prop.chest`, `prop.bag` | `tools/bpy/machines.py` |
| `struct.tidemark.*`, `struct.cinderbank.*`, `struct.ilex.*` (the capitals, outposts and stations) | `tools/bpy/tidemark.py`, `cinderbank.py`, `ilex.py`, on `city_kit.py` and `station_kit.py` |
| `struct.league.*` (the frontier's Kiln League) | `tools/bpy/frontier_league.py`, on `frontier_kit.py` |
| The crafted parts: `mat.wiring`, `mat.blade`, `mat.core`, `mat.focus`, `mat.rod`, `mat.gear`, `mat.spring`, `mat.tube`, `mat.lens`, `mat.circuit`, `mat.powercell`, `mat.casing`, `mat.strap`, `mat.weave` | `tools/bpy/crafted.py` |
| `ammo.*`, `consumable.*`, `gadget.scanner`, `mod.*`, `charm.rabbit`, `throw.*`, `potion.heal` | `tools/bpy/supplies.py` |
| `struct.post`, `struct.wall` (pre-Phase-9 legacy rows) | `tools/gen_struct.py` |
| `ship.scout`, `ship.scout.*` | `tools/bpy/scout.py`, on `tools/bpy/craft.py` |
| `prop.target` | `tools/gen_target.py` |
| `flora.*`, `veg.*` (the frontier's trees, rocks and ground cover) and their sheets `tex/flora_*` | `tools/bpy/frontier_flora.py` |

Each row in `art/manifest.json` names its generator in `source`; our own
models carry `author: "Space Adventure"`, the kit ones `author: "Quaternius"`
and the pack's page in `source_url`; both are `license: "CC0"` (the two
dungeon mobs above are the exception).

## If an outside asset is ever added again

Verify the licence per model at download time and record it here and in the
manifest row (`license`, `source_url`, `author`). Do not assume a pack's
licence covers every model in it; aggregators mix CC0 and CC-BY, and CC-BY
obliges a credit line in the shipped game. `tools/import_pack.mjs` only
finishes our own Blender exports now: an outside model needs its own
conversion step.
