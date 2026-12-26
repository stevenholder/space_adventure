# The neutral item set

Owner's decision, 2026-12-24. Every item has a **neutral** model without a maker
or faction, and that is the one the game uses. A maker's version (Rivet Works,
Lumen Instruments, Switchback Cooperative) is an extra, only where it adds
something: guns, attachments, tools, packs. Melee weapons, materials, components
and ammunition have the neutral one only.

## Look

The same as the neutral shuttle and buggy.

| Part | Colour and material |
|---|---|
| Panels | Off-white enamel, chipped at the edges, not metallic |
| Frame, barrel, moving parts | Graphite and dark steel, bright on worn edges |
| Accent | **One** orange part, a band or a lever |
| Grip | Black stippled rubber |
| Light | Small cyan lamps, only on what has power |

Melee is frontier work gear (machete, fire axe, sledgehammer). A powered one may
be science fiction, with the same cyan light. No fantasy shapes.

## Quality

- Made from a detailed source and baked, or built from parts in the same paint:
  `art/README.md` "Detailed items".
- `weapon.sidearm` is the measure: about 14,000 triangles, a 2048 px atlas
  and a 1024 px one. A long gun: 15,000 to 21,500, one
  2048 px atlas. An attachment: 1,500 to 7,100 triangles, one 1024 px atlas.
- The icon is a picture of the real model, 256 px on a clear background, and
  has to read at 24 and 48 px.
- Grip, mounts, scale and moving parts stay where the hands and the server
  expect them.

## How an item is made

`art/tools/items.sh SCRIPT OUT_DIR ID…` builds, bakes, draws the icon and writes
the manifest row. SCRIPT is a `tools/bpy` file that ends in
`build(ITEMS, __file__)`; `attachments.py` is the example. `views` gives an item its
own icon camera, `margin` keeps a lamp off its neighbour in a small atlas.

| Kind | Asset id | Folder | Origin and size | Triangles, atlas |
|---|---|---|---|---|
| Material | the item's id (`mat.*`) | `items/` | base at the origin, up +Y, at most 0.4 m wide | 300–5,000, 512 px |
| Freight case | `freight.*` | `items/` | the same, 0.60 x 0.40 m, 0.36 m from one to the next (it stacks) | 5,000–9,000, 1024 px |
| Component | `prop.component.*` | `props/` | the same | 1,000–5,000, 512 px |
| Ammunition, mod, medical, scanner, charm | the item's id | `items/` | the same | 800–5,000, 512 px |
| Throwable, flask | `throw.*`, `potion.heal` | `items/` | upright, centred on its middle, `grip` | 1,500–5,000, 512 px |
| Tool | `tool.*` | `weapons/` | as today: −Z forward, `grip`, `muzzle` | 4,000–12,000, 1024 px |
| Melee | `melee.*` | `items/` | as today: blade along −Z, edge +Y, `grip`, `muzzle`, `fore` | 2,000–12,000, 1024 px |
| Undersuit | `undersuit.*` | `items/` | a folded pile 0.3 m wide, base at the origin (`tools/undersuits.sh`); the worn garment is `armor/undersuit.<body>.glb` | 2,500, 1024 px tile |
| Placed station, chest, dropped bag | `prop.<name>` | `props/` | base at the origin, front −Z, inside its box in `sim/props.go` PropBoxes (`tools/bpy/machines.py`) | 5,000–10,000, 1024 px |

A material that is not made by people (ore, ice, hide) has its natural colours
and no orange part.
