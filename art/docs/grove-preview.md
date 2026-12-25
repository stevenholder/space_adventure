# Grove comparison · #369

An opt-in, visual-only stand of the approved trees and medicinal plants on Haven's real terrain, south-west of the port. Nothing ships: the models stay private until their provenance and redistribution are reviewed, and without `-grove` the client is as before. The server does not know the stand, so nothing in it collides, has an entity id or can be harvested.

Use a separate local output folder outside the repository. TREES holds `Tree0..2.glb` and `Bark`, `Normal`, `Leaves`, `Emerald`, `Golden` as PNG. PLANTS holds `V3-LOD0..2.glb`. The builder checks triangle counts, part names, embedded maps and image sizes.

```sh
node art/tools/grove-preview.mjs TREES PLANTS OUTPUT
dotnet build client/godot -m:1
godot --headless --path client/godot --import
godot --headless --path client/godot -- -selftest
```

Play with the usual client arguments and `-artDir OUTPUT/grove -grove` after the Godot argument separator. `-groveTrees N` changes the number of trees (250, at most 500). Leave out `-grove` for the same walk without the stand. If a file is missing the client warns and keeps the normal coast.

## The same walk, off and on

Both scripts walk the stand's path from north to south, whether or not the stand is there. Use an isolated Haven server on an unused port. The scripts head for the path in a straight line, so start the character in the open north of it (about 110 m west and 145 m south of the port): from the port's own spawn point a building is in the way.

```sh
-playtest test/playtest/grove-review.pt -playtestDir SHOTS     # stills, then frames of the walk at 15 a second
-playtest test/playtest/grove-metrics.pt -playtestDir METRICS  # walk.csv, with --disable-vsync before the separator
```

Match the frames of two runs by the metres in their `grove-frame` lines. Keep metrics and capture in separate runs, and run nothing else beside them.

## First measurements

RTX 5090, 1920×1080, no vsync, about 1,450 frames of one walk per run, first 30 left out, other programs on the GPU. Two runs each, 500 trees once.

| | off | 250 trees | 500 trees |
| --- | --- | --- | --- |
| Viewport GPU, median | 0.61 ms | 0.77–0.78 ms | 1.02 ms |
| Viewport GPU, p95 | 0.65–0.66 ms | 0.93–1.03 ms | 1.29 ms |
| Frame interval, p95 | 10.5–11.8 ms | 10.8–11.9 ms | 11.1 ms |
| Render CPU, median | 0.39–0.45 ms | 0.57–0.62 ms | 0.67 ms |
| Draw calls, median / most | 155 / 249 | 628 / 816 | 714 / 953 |
| Primitives, median | 6.2 M | 7.7 M | 8.9 M |
| Texture memory | 654 MB | 783 MB | 775 MB |
| Buffer memory | 107 MB | 109 MB | 109 MB |

The frame interval is bound by the CPU here and moves more between runs than with the stand. One fast graphics card says nothing about a slow one.

## What to look at

- The hand-over between levels of detail is a fixed pattern of pixels, visible close up at about 6 m on large leaves. The game has no temporal anti-aliasing to hide it.
- Trees farther than about 13 m throw the shadow of a simple stand-in shape.
- The coast's grass stays between the trees; its own trees and rocks make room for the stand.
- The player walks through trunks and branches.

## Open under #369

Collision, harvesting, fruit picking and regrowth (these need their own gameplay contract), slower graphics cards, how the hand-over looks in motion, texture compression, and the rights review. The shipped default does not change while #367 and #368 are open.
