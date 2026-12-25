"""Run in Blender against the baked world-space triangles from BuildReview."""
import csv
import struct
import sys
from pathlib import Path

import numpy as np
from mathutils.bvhtree import BVHTree

root = Path(sys.argv[-1])
dest = root / "Review"
names = ["Athletic", "Curvy", "Husky"]
defaults = [(82, 8), (21, 49), (32, 60)]
grid = [(0, 0), (100, 0), (0, 100), (50, 0), (0, 50), (50, 50), (33, 33)]


def contacts(frame):
    points = [[[] for _ in range(8)] for _ in names]
    faces = [[[] for _ in range(8)] for _ in names]
    with (root / f"{frame}.bin").open("rb") as source:
        while header := source.read(16):
            j, k, n, m = struct.unpack("<4i", header)
            xyz = np.fromfile(source, "<f4", 3*n).reshape(n, 3)
            ix = np.fromfile(source, "<i4", m) if m else np.arange(n)
            faces[j][k].extend((ix.reshape(-1, 3) + len(points[j][k])).tolist())
            points[j][k].extend(xyz.tolist())
    for j in range(3):
        if not all(faces[j][:5]):
            raise ValueError(f"Missing geometry at {frame}, {names[j]}")
        trees = [BVHTree.FromPolygons(points[j][k], faces[j][k], all_triangles=True)
                 for k in range(8)]
        yield [len(trees[0].overlap(tree)) for tree in trees[1:]]


with (dest / "Intersections.csv").open("w", newline="") as report:
    combined = csv.writer(report)
    combined.writerow("Test,Frame,Build,Lean,Muscle,Heavy,Belt,Pouches,Abdomen,Thigh,Back,Chest,Other armor".split(","))
    for filename, frames in [("contacts", range(240)), ("grid", range(1000, 2680, 24))]:
        with (dest / (filename + ".csv")).open("w", newline="") as raw:
            writer = csv.writer(raw)
            writer.writerow("frame,preset,belt,pouch,abs,thigh,back,chest,other".split(","))
            for i in frames:
                for j, counts in enumerate(contacts(i)):
                    writer.writerow([i, "BCD"[j], *counts])
                    if i < 240:
                        title, frame = "Multiplayer replay", i
                        muscle, heavy = defaults[j]
                    else:
                        title = "Triangle sample"
                        sample, offset = divmod(i - 1000, 240)
                        frame = offset // 24
                        muscle, heavy = grid[sample]
                    combined.writerow([title, frame, names[j], 100-muscle-heavy, muscle, heavy, *counts])
                    if any(counts[:4]):
                        print("CONTACT", i, names[j], counts[:4])
