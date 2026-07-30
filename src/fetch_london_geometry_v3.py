#!/usr/bin/env python3
"""
fetch_london_geometry_v3.py

v2 threw away everything except footprint + height. OSM actually carries a
"Simple 3D Buildings" schema that models landmarks properly, and central London
is very well mapped in it. v3 keeps all of it:

  * building:part  - the Palace of Westminster, Westminster Abbey, St Pancras
                     etc. are one outline subdivided into many parts, each with
                     its own height and roof. Parents with parts are NOT
                     extruded (per the schema), the parts are.
  * roof:shape     - gabled / hipped / pyramidal / dome / onion / spire / round
                     / skillion, plus roof:height and roof:direction. This is
                     what turns a skyline of boxes into actual rooftops.
  * colours        - building:colour / roof:colour, and a material -> colour
                     fallback (brick, glass, stone, slate, copper...).

Output: data/london_buildings_v3.json
Run:    python3 fetch_london_geometry_v3.py
"""

import json
import math
import os
import re
import sys
import time
import urllib.parse
import urllib.request

ORIGIN_LAT = 51.500729
ORIGIN_LON = -0.124625
M_PER_DEG_LAT = 111320.0
M_PER_DEG_LON = 111320.0 * math.cos(math.radians(ORIGIN_LAT))

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "data", "london_buildings_v3.json")

ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]


def bstr(r):
    dlat, dlon = r / M_PER_DEG_LAT, r / M_PER_DEG_LON
    return "%.6f,%.6f,%.6f,%.6f" % (ORIGIN_LAT - dlat, ORIGIN_LON - dlon,
                                    ORIGIN_LAT + dlat, ORIGIN_LON + dlon)


def overpass(query, label):
    body = urllib.parse.urlencode({"data": query}).encode()
    last = None
    for base in ENDPOINTS:
        for attempt in (1, 2, 3):
            try:
                sys.stderr.write("  [%s] %s try %d\n" % (label, base.split("/")[2], attempt))
                sys.stderr.flush()
                req = urllib.request.Request(
                    base, data=body,
                    headers={"Content-Type": "application/x-www-form-urlencoded",
                             "User-Agent": "bigben-flight-view/3.0"})
                with urllib.request.urlopen(req, timeout=600) as r:
                    els = json.loads(r.read().decode("utf-8", "replace")).get("elements", [])
                sys.stderr.write("  [%s] ok, %d elements\n" % (label, len(els)))
                return els
            except Exception as exc:  # noqa: BLE001
                last = exc
                sys.stderr.write("  [%s] fail: %s\n" % (label, exc))
                time.sleep(6)
    raise RuntimeError("all mirrors failed for %s: %s" % (label, last))


# ---------------------------------------------------------------- colours
CSS = {
    "white": "#f2f0ea", "black": "#2a2a2c", "grey": "#9a9a99", "gray": "#9a9a99",
    "silver": "#c3c3c3", "red": "#a5453c", "darkred": "#7d332c", "maroon": "#6e3230",
    "brown": "#8a6247", "sandybrown": "#c9a077", "tan": "#c5aa84", "beige": "#ddd3bc",
    "cream": "#e8dfc8", "yellow": "#d9c184", "gold": "#c8a15e", "orange": "#c08246",
    "green": "#5f7a5a", "darkgreen": "#3f5540", "olive": "#7a7a52", "teal": "#4d7d7d",
    "blue": "#5b7797", "darkblue": "#3b4f6b", "lightblue": "#9db8cd", "navy": "#33445e",
    "purple": "#6d5a75", "pink": "#c9a3a3", "cyan": "#8fb8bd", "lightgrey": "#c4c4c1",
    "lightgray": "#c4c4c1", "darkgrey": "#6b6b6b", "darkgray": "#6b6b6b",
    "sandstone": "#cbb894", "limestone": "#d2c9ac",
}
MATERIAL = {
    "brick": "#9c6b52", "red_brick": "#9a5c46", "brownstone": "#8d6247",
    "glass": "#7d97ad", "mirror": "#8fa8bd", "metal": "#9aa3ab", "steel": "#98a1a9",
    "concrete": "#a8a49c", "cement_block": "#a5a29a", "stone": "#c3bda9",
    "limestone": "#d2c9ac", "sandstone": "#cbb894", "marble": "#ddd8cc",
    "granite": "#8f8d8a", "plaster": "#d3ccbd", "render": "#d6cfc0",
    "wood": "#8a6a4a", "timber_framing": "#9c7a56", "tile": "#a2705a",
    "roof_tiles": "#8c5a44", "slate": "#4f545a", "copper": "#6fae9e",
    "lead": "#7a8189", "zinc": "#8b9198", "tar_paper": "#3c3c3e",
    "eternit": "#9b9b96", "asbestos": "#a3a39d", "gravel": "#8e8a80",
    "thatch": "#b79a63", "shingle": "#7d6a55", "bronze": "#8a6a45",
}
HEX = re.compile(r"^#?([0-9a-fA-F]{6})$")
HEX3 = re.compile(r"^#?([0-9a-fA-F]{3})$")


def parse_colour(v):
    if not v:
        return None
    s = str(v).strip().lower()
    m = HEX.match(s)
    if m:
        return int(m.group(1), 16)
    m = HEX3.match(s)
    if m:
        d = m.group(1)
        return int(d[0] * 2 + d[1] * 2 + d[2] * 2, 16)
    s = s.split(";")[0].strip()
    if s in CSS:
        c = CSS[s]
        m = HEX.match(c)
        if m:
            return int(m.group(1), 16)
    return None


def colour_of(tags, keys, mat_keys):
    for k in keys:
        c = parse_colour(tags.get(k))
        if c is not None:
            return c
    for k in mat_keys:
        v = tags.get(k)
        if v:
            mv = MATERIAL.get(str(v).strip().lower())
            if mv:
                return int(mv[1:], 16)
    return None


# ---------------------------------------------------------------- heights
DEFAULT_BY_KIND = {
    "house": 7.0, "detached": 7.5, "semidetached_house": 7.5, "terrace": 9.5,
    "residential": 12.0, "apartments": 16.0, "bungalow": 4.5, "hut": 3.0,
    "shed": 3.0, "garage": 3.0, "garages": 3.2, "roof": 4.0, "carport": 3.0,
    "church": 16.0, "cathedral": 30.0, "chapel": 11.0, "temple": 14.0,
    "mosque": 14.0, "synagogue": 14.0, "school": 11.0, "university": 16.0,
    "college": 14.0, "hospital": 20.0, "hotel": 22.0, "commercial": 16.0,
    "office": 24.0, "retail": 11.0, "supermarket": 9.0, "industrial": 11.0,
    "warehouse": 10.0, "civic": 16.0, "government": 20.0, "public": 16.0,
    "train_station": 18.0, "transportation": 14.0, "stadium": 26.0,
    "museum": 20.0, "kiosk": 3.0, "service": 3.5, "greenhouse": 4.0,
    "construction": 14.0, "pavilion": 6.0, "boathouse": 5.0,
}
ROOF_SHAPE = {
    "flat": 0, "gabled": 1, "hipped": 2, "pyramidal": 3, "skillion": 4,
    "dome": 5, "onion": 6, "round": 7, "spire": 8, "cone": 8, "conical": 8,
    "half-hipped": 2, "gambrel": 1, "mansard": 2, "saltbox": 1,
    "double_saltbox": 1, "hipped-and-gabled": 2, "side_hipped": 2,
    "quadruple_saltbox": 1, "crosspitched": 2, "cross_gabled": 1,
}


def parse_len(v):
    if v is None:
        return None
    s = str(v).strip().lower().replace(",", ".")
    if not s:
        return None
    mult = 1.0
    if s.endswith("'") or s.endswith("ft"):
        mult = 0.3048
        s = s.rstrip("ft").rstrip("'").strip()
    elif s.endswith("m"):
        s = s[:-1].strip()
    num = ""
    for ch in s:
        if ch.isdigit() or (ch == "." and "." not in num):
            num += ch
        elif num:
            break
    if not num:
        return None
    try:
        val = float(num) * mult
    except ValueError:
        return None
    return val if 0 < val <= 1200 else None


def height_of(tags):
    for key in ("height", "building:height", "est_height"):
        h = parse_len(tags.get(key))
        if h:
            return h, True
    for key in ("building:levels", "levels"):
        lv = parse_len(tags.get(key))
        if lv:
            return max(2.5, lv * 3.15 + 1.2), True
    kind = tags.get("building") or tags.get("building:part")
    if kind in (None, "yes", "true", "1"):
        kind = tags.get("building:use") or tags.get("amenity") or ""
    return DEFAULT_BY_KIND.get(kind, 10.0), False


def min_height_of(tags):
    v = parse_len(tags.get("min_height"))
    if v:
        return v
    lv = parse_len(tags.get("building:min_level"))
    return lv * 3.15 if lv else 0.0


def to_local(lat, lon):
    return ((lon - ORIGIN_LON) * M_PER_DEG_LON, -(lat - ORIGIN_LAT) * M_PER_DEG_LAT)


def ring_area(pts):
    a = 0.0
    n = len(pts)
    for i in range(n):
        x1, z1 = pts[i]
        x2, z2 = pts[(i + 1) % n]
        a += x1 * z2 - x2 * z1
    return a * 0.5


def simplify(pts, tol):
    if len(pts) < 5:
        return pts

    def dp(chunk):
        if len(chunk) < 3:
            return chunk
        ax, az = chunk[0]
        bx, bz = chunk[-1]
        dx, dz = bx - ax, bz - az
        seg = math.hypot(dx, dz)
        worst, wi = -1.0, 0
        for i in range(1, len(chunk) - 1):
            px, pz = chunk[i]
            d = (math.hypot(px - ax, pz - az) if seg < 1e-9
                 else abs(dx * (az - pz) - (ax - px) * dz) / seg)
            if d > worst:
                worst, wi = d, i
        if worst <= tol:
            return [chunk[0], chunk[-1]]
        return dp(chunk[: wi + 1])[:-1] + dp(chunk[wi:])

    xs = [p[0] for p in pts]
    i0, i1 = xs.index(min(xs)), xs.index(max(xs))
    if i0 > i1:
        i0, i1 = i1, i0
    out = dp(pts[i0: i1 + 1])[:-1] + dp(pts[i1:] + pts[: i0 + 1])[:-1]
    return out if len(out) >= 3 else pts


def prep(el, tol, min_area):
    geom = el.get("geometry")
    if not geom:
        return None
    pts = []
    for g in geom:
        if g is None or "lat" not in g:
            return None
        pts.append(to_local(g["lat"], g["lon"]))
    if len(pts) > 2 and abs(pts[0][0] - pts[-1][0]) < 1e-6 and abs(pts[0][1] - pts[-1][1]) < 1e-6:
        pts.pop()
    if len(pts) < 3 or abs(ring_area(pts)) < min_area:
        return None
    pts = simplify(pts, tol)
    if len(pts) < 3:
        return None
    area = ring_area(pts)
    if abs(area) < min_area * 0.6:
        return None
    if area < 0:
        pts.reverse()

    tags = el.get("tags", {})
    h, _ = height_of(tags)
    mh = min_height_of(tags)
    if mh >= h:
        mh = 0.0

    rec = {"p": [int(round(v * 10)) for xz in pts for v in xz], "h": round(h, 1)}
    if mh > 0.5:
        rec["b"] = round(mh, 1)

    shape = ROOF_SHAPE.get(str(tags.get("roof:shape", "")).strip().lower())
    rh = parse_len(tags.get("roof:height"))
    if shape and shape != 0:
        rec["rs"] = shape
        if not rh:
            # sensible defaults when only the shape is tagged
            rh = {1: 3.5, 2: 3.0, 3: 5.0, 4: 2.5, 5: 8.0, 6: 9.0, 7: 3.0, 8: 12.0}[shape]
        rh = min(rh, max(1.0, h * 0.75))
        rec["rh"] = round(rh, 1)
        d = tags.get("roof:direction") or tags.get("roof:orientation")
        if d:
            if str(d).strip().lower() == "across":
                rec["rd"] = -2
            elif str(d).strip().lower() == "along":
                rec["rd"] = -1
            else:
                dv = parse_len(d)
                if dv is not None:
                    rec["rd"] = int(dv) % 360

    c = colour_of(tags, ("building:colour", "building:color", "colour"),
                  ("building:material", "material"))
    if c is not None:
        rec["c"] = c
    rc = colour_of(tags, ("roof:colour", "roof:color"), ("roof:material",))
    if rc is not None:
        rec["k"] = rc

    name = tags.get("name")
    if name and h >= 45:
        rec["n"] = name[:44]
    return rec


def main():
    # 1) every building:part in central London, plus the ids of their parents
    parts_q = ('[out:json][timeout:580];'
               '(way["building:part"](%s);'
               ' relation["building"]["type"="building"](%s););out geom;' % (bstr(4200), bstr(4200)))

    plan = [
        ("parts <=4.2km", 0.8, 4.0, parts_q),
        ("t1 <=1.6km all", 1.0, 6.0,
         '[out:json][timeout:580];(way["building"](%s);'
         'relation["building"]["type"="multipolygon"](%s););out geom;' % (bstr(1600), bstr(1600))),
        ("t2 <=3.6km >=55m2", 2.0, 55.0,
         '[out:json][timeout:580];way["building"](%s);out geom;' % bstr(3600)),
        ("t3 <=8km >=12m", 3.0, 40.0,
         '[out:json][timeout:580];(way["building"](if:number(t["height"])>=12)(%s);'
         'way["building"]["building:levels"~"^([4-9]|[1-9][0-9])$"](%s););out geom;'
         % (bstr(8000), bstr(8000))),
        ("t4 <=17km >=32m", 4.5, 60.0,
         '[out:json][timeout:580];(way["building"](if:number(t["height"])>=32)(%s);'
         'way["building"]["building:levels"~"^(1[0-9]|[2-9][0-9])$"](%s););out geom;'
         % (bstr(17000), bstr(17000))),
        ("landmarks", 1.2, 15.0,
         '[out:json][timeout:400];(way["man_made"="tower"](if:number(t["height"])>=25)(%s);'
         'way["man_made"="chimney"](if:number(t["height"])>=25)(%s);'
         'way["historic"="monument"](if:number(t["height"])>=15)(%s););out geom;'
         % (bstr(17000), bstr(17000), bstr(17000))),
    ]

    seen = set()
    buildings = []
    part_footprints = []          # bboxes of parts, so parents are not double-drawn
    stats = {"parts": 0, "roofs": 0, "coloured": 0}

    for label, tol, min_area, q in plan:
        try:
            els = overpass(q, label)
        except RuntimeError as exc:
            sys.stderr.write("!! skipping %s: %s\n" % (label, exc))
            continue
        is_parts = label.startswith("parts")
        added = 0
        for el in els:
            tags = el.get("tags", {})
            if el.get("type") == "relation":
                outer = [m for m in el.get("members", []) if m.get("role") == "outer"]
                if not outer:
                    continue
                el = {"tags": tags, "geometry": outer[0].get("geometry")}
            if not is_parts and tags.get("building:part") and not tags.get("building"):
                continue
            rec = prep(el, tol, min_area)
            if not rec:
                continue

            xs = rec["p"][0::2]
            zs = rec["p"][1::2]
            box = (min(xs), max(xs), min(zs), max(zs))

            if is_parts:
                part_footprints.append(box)
                rec["pt"] = 1
                stats["parts"] += 1
            else:
                # a plain outline sitting exactly on top of modelled parts would
                # bury them in a box, so drop it (Simple 3D Buildings rule)
                covered = False
                for pb in part_footprints:
                    if (box[0] >= pb[0] - 40 and box[1] <= pb[1] + 40 and
                            box[2] >= pb[2] - 40 and box[3] <= pb[3] + 40):
                        covered = True
                        break
                    # or this outline wholly contains a part cluster
                    if (pb[0] >= box[0] and pb[1] <= box[1] and
                            pb[2] >= box[2] and pb[3] <= box[3]):
                        covered = True
                        break
                if covered:
                    continue

            k = (rec["p"][0], rec["p"][1], rec["h"], len(rec["p"]))
            if k in seen:
                continue
            seen.add(k)
            if "rs" in rec:
                stats["roofs"] += 1
            if "c" in rec or "k" in rec:
                stats["coloured"] += 1
            buildings.append(rec)
            added += 1
        sys.stderr.write("  [%s] kept %d (total %d)\n" % (label, added, len(buildings)))

    if len(buildings) < 500:
        sys.stderr.write("FATAL: only %d buildings\n" % len(buildings))
        return 1

    buildings.sort(key=lambda r: -(r["p"][0] ** 2 + r["p"][1] ** 2))
    payload = {"origin": {"lat": ORIGIN_LAT, "lon": ORIGIN_LON}, "unit": "decimetre",
               "count": len(buildings), "buildings": buildings}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as fh:
        json.dump(payload, fh, separators=(",", ":"))

    sys.stderr.write(
        "\nwrote %s\n  buildings: %d\n  building:parts: %d\n  shaped roofs: %d\n"
        "  tagged colours: %d\n  size: %.2f MB\n"
        % (OUT, len(buildings), stats["parts"], stats["roofs"], stats["coloured"],
           os.path.getsize(OUT) / 1048576.0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
