"""Makes a buggy or utility rover ready for `vehicle.cockpit.v1`: takes the
steering wheel that is one piece with its body out, and adds the `cockpit`
mount at the driver's eye.

    python art/tools/cockpit_fit.py <in.glb> <out.glb>

Only the body's index list and the node list change; vertices, textures and
the wheels stay byte for byte. Each old wheel is the ring measured on that
model, from the driver's eye: centre x, y, z, tilt, radius (m, radians). A
model that already has the mount is refused, so it is never cut twice.
"""
import json
import struct
import sys

import numpy as np

RINGS = {
    "buggy.neutral": (-0.012, -0.312, -0.572, 0.927, 0.236),
    "buggy.rivet": (-0.040, -0.305, -0.578, 0.558, 0.244),
    "buggy.lumen": (0.004, -0.341, -0.634, 0.589, 0.232),
    "buggy.switchback": (-0.019, -0.355, -0.561, 0.599, 0.229),
    "utility.neutral": (0.273, -0.320, -0.767, 0.751, 0.269),
    "utility.rivet": (0.124, -0.208, -0.651, 0.874, 0.277),
    "utility.lumen": (0.153, -0.309, -0.797, 0.855, 0.330),
    "utility.switchback": (0.184, -0.210, -0.615, 0.940, 0.255),
}
# On all eight the old wheel stands clear of the rest of the body, so a disc round
# it takes it whole: this much wider than the ring, this far along the axis.
WIDER = 0.130
DEPTH = (-0.130, 0.200)
STUB = (0.140, -0.170)   # and the hub's stub behind it: this wide, this deep


def main(src, dst):
    raw = open(src, "rb").read()
    n = struct.unpack("<I", raw[12:16])[0]
    j, blob = json.loads(raw[20:20 + n]), bytearray(raw[20 + n + 8:])
    nodes = {x.get("name"): x for x in j["nodes"]}
    if "cockpit" in nodes:
        sys.exit(f"{src}: already has a cockpit mount")
    name = next(k for k in nodes if k and k.startswith("vehicle."))
    cx, cy, cz, tilt, radius = RINGS[name.removeprefix("vehicle.")]
    eye = np.array(nodes["seat.driver"]["translation"])
    axis = np.array([0, np.sin(tilt), np.cos(tilt)])

    def view(i):
        a = j["accessors"][i]
        v = j["bufferViews"][a["bufferView"]]
        t = {5126: "<f4", 5125: "<u4", 5123: "<u2"}[a["componentType"]]
        w = {"SCALAR": 1, "VEC3": 3}[a["type"]]
        if v.get("byteStride", 0) not in (0, w * np.dtype(t).itemsize):
            sys.exit("interleaved buffers are not handled")
        at = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        return np.frombuffer(blob, t, a["count"] * w, at).reshape(-1, w)

    gone = total = 0
    for p in j["meshes"][nodes["body"]["mesh"]]["primitives"]:
        d = view(p["attributes"]["POSITION"]).astype(float) - eye - [cx, cy, cz]
        along = d @ axis
        out = np.linalg.norm(d - along[:, None] * axis, axis=1)
        hit = (out < radius + WIDER) & (along > DEPTH[0]) & (along < DEPTH[1])
        hit |= (out < STUB[0]) & (along > STUB[1]) & (along < DEPTH[1])
        idx = view(p["indices"])
        tri = idx.reshape(-1, 3)
        keep = tri[~hit[tri].all(1)].copy()
        idx.flags.writeable = True
        idx[:keep.size, 0] = keep.ravel()
        a = j["accessors"][p["indices"]]
        a["count"] = int(keep.size)
        if "max" in a:
            a["max"], a["min"] = [int(keep.max())], [int(keep.min())]
        gone, total = gone + len(tri) - len(keep), total + len(keep)
    j["nodes"].append({"name": "cockpit", "translation": [float(x) for x in eye]})
    k = len(j["nodes"]) - 1
    root = nodes[name]
    if "seat.driver" in [j["nodes"][c].get("name") for c in root.get("children", [])]:
        root["children"].append(k)
    else:
        j["scenes"][j.get("scene", 0)]["nodes"].append(k)
    head = json.dumps(j, separators=(",", ":")).encode()
    head += b" " * (-len(head) % 4)
    with open(dst, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(head) + 8 + len(blob)))
        f.write(struct.pack("<II", len(head), 0x4E4F534A) + head)
        f.write(struct.pack("<II", len(blob), 0x004E4942) + blob)
    print(f"{name}: {gone} triangles of the old wheel out, {total} left in the body")


if __name__ == "__main__":
    main(*sys.argv[1:3])
