#!/usr/bin/env python3
"""
build_bigben_view_v3.py

Assembles the single self-contained viewer:

    template_bigben_view_v6.html
  + vendor/three.min.js                 (inlined, so the 3D engine never
                                         depends on a CDN being reachable)
  + data/london_buildings_v1.json       (7k real OSM buildings, inlined)
  ------------------------------------------------------------------
  = bigben_flight_view_v1.html          (double-click to open)

Only live flight data and satellite tiles are fetched at run time.

Run: python3 build_bigben_view_v3.py
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TPL = os.path.join(HERE, "template_bigben_view_v6.html")
THREE = os.path.join(HERE, "vendor", "three.min.js")
DATA = os.path.join(HERE, "data", "london_buildings_v4.json")
OUT = os.path.join(HERE, "bigben_flight_view_v6.html")


def main():
    for path in (TPL, THREE, DATA):
        if not os.path.exists(path):
            sys.stderr.write("missing input: %s\n" % path)
            return 1

    html = open(TPL, encoding="utf-8").read()
    three = open(THREE, encoding="utf-8").read()
    data = open(DATA, encoding="utf-8").read()

    # sanity check the payload before we bake it in
    parsed = json.loads(data)
    n = len(parsed.get("buildings", []))
    if n < 100:
        sys.stderr.write("building payload looks wrong (%d buildings)\n" % n)
        return 1

    # a literal "</script>" inside inlined JS would close the tag early
    for name, blob in (("three.js", three), ("building data", data)):
        if "</script" in blob.lower():
            sys.stderr.write("!! %s contains a script close tag, escaping it\n" % name)

    three = three.replace("</script", "<\\/script")
    data = data.replace("</script", "<\\/script")

    for token, blob in (("/*__THREE__*/", three), ("/*__BUILDINGS__*/", data)):
        if token not in html:
            sys.stderr.write("template is missing %s\n" % token)
            return 1
        html = html.replace(token, blob, 1)

    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(html)

    size = os.path.getsize(OUT)
    sys.stderr.write(
        "built %s\n  buildings: %s\n  size: %.2f MB\n"
        % (OUT, "{:,}".format(n), size / 1048576.0)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
