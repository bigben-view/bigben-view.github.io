#!/usr/bin/env python3
"""
clean_london_data_v4.py

Fixes a Simple 3D Buildings violation left in the v3 data.

Under that schema, a way carrying `building:part` children is a *container*: the
parts are the solid geometry and the outline itself must not be extruded. v3
tried to catch this with a bbox test at fetch time, but that test only saw parts
already collected, so containers whose parts arrived later slipped through.

The London Eye was the worst case: OSM models it beautifully as ~250 parts (each
passenger pod, each spoke, the rim), and *also* carries a parent outline tagged
height=136.5 m, 26 x 135 m footprint, roof=round. Extruded, that parent is a
136 m slab with a giant curved cap sitting straight through the wheel.

This pass re-derives containment properly over the finished dataset: any
non-part building whose footprint encloses 3 or more part centroids is dropped.

Input:  data/london_buildings_v3.json
Output: data/london_buildings_v4.json
Run:    python3 clean_london_data_v4.py
"""

import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "data", "london_buildings_v3.json")
OUT = os.path.join(HERE, "data", "london_buildings_v4.json")

CELL = 500          # spatial grid cell, decimetres (50 m)
MIN_PARTS = 3       # parts enclosed before an outline counts as a container

# Open structures whose OSM envelope must never be extruded as a solid.
OPEN_STRUCTURES = {"London Eye"}


def bbox(b):
    xs = b["p"][0::2]
    zs = b["p"][1::2]
    return min(xs), max(xs), min(zs), max(zs)


def centroid(b):
    xs = b["p"][0::2]
    zs = b["p"][1::2]
    return sum(xs) / len(xs), sum(zs) / len(zs)


def main():
    if not os.path.exists(SRC):
        sys.stderr.write("missing %s\n" % SRC)
        return 1
    data = json.load(open(SRC))
    B = data["buildings"]

    parts = [b for b in B if b.get("pt")]
    sys.stderr.write("loaded %d buildings, %d of them building:parts\n" % (len(B), len(parts)))

    # spatial index over part centroids
    grid = collections.defaultdict(list)
    for p in parts:
        cx, cz = centroid(p)
        grid[(int(cx // CELL), int(cz // CELL))].append((cx, cz))

    kept, dropped, dropped_named = [], 0, []
    for b in B:
        is_part = bool(b.get("pt"))
        x0, x1, z0, z1 = bbox(b)
        w, l = x1 - x0, z1 - z0

        # Named envelopes that are open structures rather than solids. These
        # have to be listed explicitly: OSM tags the whole 26 x 135 m London
        # Eye wheel as a single building:part, 136.5 m tall with a round roof,
        # and extruded that is a slab straight through the middle of the wheel.
        # A generic "part enclosing other parts" rule does not work here, since
        # the same shape describes The Shard and Sky Garden, which are solid
        # towers that must stay.
        if b.get("n") in OPEN_STRUCTURES:
            dropped += 1
            dropped_named.append("%s (%.0f m, %.0f x %.0f m) open structure envelope"
                                 % (b["n"], b["h"], w / 10.0, l / 10.0))
            continue

        if is_part:
            kept.append(b)
            continue
        if w < 80 and l < 80:
            kept.append(b)
            continue
        need = MIN_PARTS

        mine = centroid(b)
        n = 0
        for gx in range(int(x0 // CELL), int(x1 // CELL) + 1):
            for gz in range(int(z0 // CELL), int(z1 // CELL) + 1):
                for (cx, cz) in grid.get((gx, gz), ()):
                    if cx == mine[0] and cz == mine[1]:
                        continue                      # do not count itself
                    if x0 <= cx <= x1 and z0 <= cz <= z1:
                        n += 1
                        if n >= need:
                            break
                if n >= need:
                    break
            if n >= need:
                break
        if n >= need:
            dropped += 1
            dropped_named.append("%s (%.0f m, %.0f x %.0f m%s)" % (
                b.get("n") or "unnamed", b["h"], w / 10.0, l / 10.0,
                ", building:part" if is_part else ""))
            continue
        kept.append(b)

    data["buildings"] = kept
    data["count"] = len(kept)
    with open(OUT, "w") as fh:
        json.dump(data, fh, separators=(",", ":"))

    sys.stderr.write(
        "dropped %d container outlines, kept %d\nwrote %s (%.2f MB)\n"
        % (dropped, len(kept), OUT, os.path.getsize(OUT) / 1048576.0))
    if dropped_named:
        sys.stderr.write("named containers removed:\n")
        for nm in sorted(set(dropped_named))[:40]:
            sys.stderr.write("  - %s\n" % nm)
    return 0


if __name__ == "__main__":
    sys.exit(main())
