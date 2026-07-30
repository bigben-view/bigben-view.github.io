# Big Ben Flight View

Live air traffic over London in 3D, seen from the top of the Elizabeth Tower
(Big Ben) at 97.6 m. Drag to look around, click an aircraft for detail.

**Live: https://bigben-view.github.io/**

Filtered by default to Heathrow and Farnborough movements. Every aircraft shows
its airline, type, route, altitude, speed and distance.

## What it does

- **Aircraft** modelled from the real ICAO type: narrowbody and widebody jets,
  quads, bizjets, turboprops, light singles, helicopters. Oriented to live
  track, flight path angle and bank, with a rim glow so they read against the
  city. Positions are dead-reckoned between polls, so motion is continuous.
- **Tags** sit above the horizon, joined to their aircraft by a leader line:

  ```
  BA   A320neo
  LHR → STR
  alt FL120  gs 290  d 12.4nm
  ```

  Click one to expand it into a full card with airport names, manufacturer,
  registration, operator, vertical rate, bearing and a photo of the airframe.
- **London** is 70,568 real OpenStreetMap buildings, including 8,776
  `building:part` volumes and 4,204 shaped roofs, so the Palace of Westminster
  has its pinnacles and Victoria Tower its 35 m pyramid. Ground is Esri
  satellite imagery in three resolution tiers.
- **Sun shadows** cast by every building, and procedural window facades that
  light up individually after dark. Scrub the time-of-day slider to see it.
- **Airport pins** for Heathrow and Farnborough, with beams tall enough to
  clear the horizon.

## Controls

| Input | Action |
| --- | --- |
| Drag | Look around |
| Scroll / pinch | Zoom |
| Click a plane | Expand its tag and open the detail card |
| `L` `T` `C` `G` `B` | Labels, trails, city, glow, big planes |
| `F` `R` `Esc` | Follow, reset, deselect |

## Data

| What | Source |
| --- | --- |
| Aircraft positions | [airplanes.live](https://airplanes.live) |
| Airline, route, airframe | [adsbdb.com](https://adsbdb.com) |
| Buildings | [OpenStreetMap](https://www.openstreetmap.org/copyright) via Overpass |
| Satellite imagery | Esri World Imagery |

Buildings are baked into `index.html` at build time, so the page carries its own
city. Only flight data and imagery are fetched at run time.

## Performance

0.21 ms per frame at 2458 x 2648 with shadows and window facades on, around 20
draw calls and 1.05 M triangles. Capped at 120 fps. Aircraft draw with
`InstancedMesh`, one call per airframe type; the shadow map is cached rather
than redrawn per frame; adaptive resolution scales pixel ratio from measured
frame rate against the display's real refresh.

## Rebuilding

`index.html` is generated. To rebuild it:

```bash
python3 src/fetch_london_geometry_v3.py   # pulls OSM buildings, slow
python3 src/clean_london_data_v4.py       # strips non-solid envelopes
python3 src/build_bigben_view_v6.py       # inlines three.js + data
```

`data/` is gitignored because it is regenerable and already baked into the page.

## Licence

three.js is MIT. Building data is OpenStreetMap, © OpenStreetMap contributors,
[ODbL](https://www.openstreetmap.org/copyright). Satellite imagery is Esri World
Imagery, subject to Esri's terms. The code here is free to use.
