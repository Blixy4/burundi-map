# Burundi Map

**Created and maintained by [Blixy4](https://github.com/Blixy4).**

**[View the live map](https://blixy4.github.io/burundi-map/)**

Interactive map of Burundi's new administrative structure: 5 provinces, 42 communes, 451 zones and 3,044 collines and quartiers. The interface is available in English, French and Kirundi.

## Files

| File | Purpose |
|---|---|
| `burundi-geo.json` | Names, IDs, population and coordinates. The map is drawn from this file. |
| `burundi-geo.geojson` | The same areas as GeoJSON, for QGIS, Leaflet, Mapbox and other GIS tools. |
| `burundi-geo.csv` | One row per area (id, level, name, parent, coordinates, population), for spreadsheets and databases. |
| `former-areas.json` | Where each of the 119 former communes is now. |
| `water.json` | Lakes and rivers. |
| `roads.json` | National roads (RN1 to RN22 and RN24). |
| `index.html`, `i18n.js` | The map and its text in English, French and Kirundi. |
| `burundi.py`, `burundi-m`, `burundi-m.cmd`, `pyproject.toml` | The `burundi-m` command-line tool (Python), its launchers and installer. |
| `burundi.mjs` | Name search and point lookup for JavaScript. |
| `dart/` | Dart and Flutter package `burundi_geo`. |
| `tools/` | Scripts that rebuild the exports and check the data. |
| `LICENSE`, `CITATION.cff`, `CHANGELOG.md` | Licence, how to cite, what changed. |

## Data format

The structure is nested: provinces, communes, zones, then `hills_neighborhoods`.

```json
{
  "id": "BH-C01-Z01-H01",
  "name": "Bisinde",
  "center": { "latitude": -3.501, "longitude": 30.1932 },
  "boundary": [[[[30.0, -3.0], [30.1, -3.0], [30.1, -3.1], [30.0, -3.0]]]]
}
```

The `boundary` in this example is shortened.

| Field | Meaning |
|---|---|
| `id` | Province code (BH, BJ, BR, BT, GT), then commune, zone and colline numbers. |
| `center` | A point inside the area, in WGS84 decimal degrees. |
| `boundary` | A list of polygons. Each polygon is a list of rings (outer ring first, then holes). Each point is `[longitude, latitude]`, as in GeoJSON `MultiPolygon` coordinates. |
| `stats` | Provinces only: counts and population `{value, year}`. |
| `unnamed_areas` | Some communes only: shapes without a named entry (protected areas and similar), drawn in grey. |

Boundaries are simplified for display. Do not use them for surveying or legal purposes.

## Use the data

The files are public. You can read them straight from GitHub, with no key or sign-up. Replace `burundi-geo.json` with `water.json` or `roads.json` for the other files.

```
https://raw.githubusercontent.com/Blixy4/burundi-map/main/burundi-geo.json
```

Download the file:

```
curl -O https://raw.githubusercontent.com/Blixy4/burundi-map/main/burundi-geo.json
```

List the provinces with their 2024 population (Python):

```python
import json, urllib.request

url = "https://raw.githubusercontent.com/Blixy4/burundi-map/main/burundi-geo.json"
data = json.load(urllib.request.urlopen(url))

for p in data["provinces"]:
    print(p["name"], p["stats"]["population"]["value"])
```

List the communes of one province (PowerShell):

```powershell
$d = Invoke-RestMethod https://raw.githubusercontent.com/Blixy4/burundi-map/main/burundi-geo.json
($d.provinces | Where-Object name -eq "Gitega").communes.name
```

List the provinces with `jq`:

```
curl -s https://raw.githubusercontent.com/Blixy4/burundi-map/main/burundi-geo.json | jq '.provinces[].name'
```

In JavaScript:

```js
const url = "https://raw.githubusercontent.com/Blixy4/burundi-map/main/burundi-geo.json";
const data = await (await fetch(url)).json();
console.log(data.provinces.map(p => p.name));
```

If you use the data, please credit it as described under [Licences](#licences).

## Command line: burundi-m

`burundi-m` finds places by name or GPS position. It needs only Python 3.8 or later.

**Install** (pick one):

```
pip install git+https://github.com/Blixy4/burundi-map
```

or download the repository and, from its folder, run `pip install .`. Then `burundi-m` works in any folder. Without installing, run `python burundi.py` from the repository folder instead.

The first run downloads `burundi-geo.json` (5.6 MB) and keeps a copy in `~/.burundi-map`. Add `--update` to download it again.

**Find a place by name:**

```
$ burundi-m locate Nyanza
"Nyanza" could be:
  1) commune   Nyanza (Burunga)
  2) zone      Nyanza (Burunga > Nyanza)
  3) colline   3 places
Which one? (number, or Enter to cancel) 1
Nyanza (commune)
  id         BR-C05
  in         Burunga
  center     -4.2645, 29.6256
  contains   13 zones
  map        https://www.openstreetmap.org/?mlat=-4.2645&mlon=29.6256#map=13/-4.2645/29.6256
```

When a name matches several kinds of place, it asks which one you mean, then which place if there are still several. Skip the question with a flag:

| Flag | Searches only |
|---|---|
| `-p` | provinces |
| `-c` | communes |
| `-z` | zones |
| `-cl` | collines |
| `-q` | quartiers (hoods) |
| `--in PLACE` | places inside a province, commune or zone |

Add `-f` (or `--former`) to a commune or province answer to see the former (pre-2025) communes or provinces it replaces. Without the flag, nothing about old names is shown.

```
$ burundi-m locate -c Nyanza -f
Nyanza (commune)
  ...
  formerly   Mabanda (Makamba): 99% of the old area is here
  formerly   Nyanza-Lac (Makamba): 100% of the old area is here
  formerly   Vugizo (Makamba): 100% of the old area is here
```

```
burundi-m locate -c Nyanza
burundi-m locate -cl Mwimbiro
burundi-m locate -q Mukaza
burundi-m locate Nyanza --in Burunga
```

Names ignore case and accents, and you can also give an id such as `BR-C05`. If you give a name that is not an exact match, it lists names that contain it. In a script (no keyboard), an ambiguous name prints the matches and exits with code 2 instead of asking.

**Find the places that hold a GPS position:**

```
$ burundi-m locate -3.3822 29.3644
province   BJ               Bujumbura
commune    BJ-C09           Mukaza
zone       BJ-C09-Z03       Mukaza
quartier   BJ-C09-Z03-H03   Quartier Mukaza
```

**Other commands:**

```
burundi-m provinces
burundi-m communes Gitega
burundi-m zones Gitega
burundi-m collines BH-C01-Z01
burundi-m search Bisinde
burundi-m info GT
burundi-m former Bisoro
```

Add `--json` anywhere in the command for JSON output. Use `-h` for help, for example `burundi-m locate -h`. In the data, a quartier is a colline whose name starts with "Quartier", which is how `-cl` and `-q` tell them apart.

As a Python module:

```python
import burundi

b = burundi.load()
chain = b.locate(-3.3822, 29.3644)
print([area["name"] for area in chain])
```

In JavaScript (Node 18 or later, and browsers):

```js
import { load } from "./burundi.mjs";

const b = await load();
console.log(b.locate(-3.3822, 29.3644).map(area => area.name));
```

## Dart and Flutter

The package in [`dart/`](dart/) loads the same data as typed classes and has the same point lookup.

```dart
final geo = await BurundiGeo.fetch();
final chain = geo.locate(-3.3822, 29.3644);
print(chain.map((a) => a.name).join(' > '));
```

See [`dart/README.md`](dart/README.md) for loading the file from app assets.

## GeoJSON and CSV

`burundi-geo.geojson` has one feature per area (3,542 named areas, plus 22 shapes with no named entry, marked `unnamed_zone_area` and `unnamed_colline_area`). Properties: `id`, `level`, `name`, `parent_id`, `latitude`, `longitude`, and for provinces `capital`, `population` and `population_year`.

`burundi-geo.csv` has the columns `id, level, name, parent_id, province, commune, zone, latitude, longitude, population, population_year`.

Both are built from `burundi-geo.json`. After you change that file, run `python tools/build_exports.py` to rebuild them, and `python tools/validate.py` to check the data. A few shapes (39 of 3,564) have tiny geometry flaws left over from simplification. GIS programs can repair them (QGIS: Fix geometries; Python: `shapely.make_valid`).

## Former communes

`former-areas.json` answers "where is the old commune X now?". Each of the 119 former communes lists the present communes that hold part of its area, with the `share` of the old area (0 to 1) inside each one. Shares under 5% are left out. The figures come from overlaying the 2016 boundaries on the present ones.

```
$ burundi-m former Bisoro
Former commune Bisoro (former province Mwaro) is now in:
  GT-C07   Mwaro            98% of the old area
```

## Map layers

Both layers are off by default. Tick their boxes to show them.

- **Lakes and rivers:** from OpenStreetMap, clipped to Burundi and simplified.
- **National roads:** OpenStreetMap ways tagged RN1 to RN24 (no RN23 was tagged). Lines may have gaps.

## Sources

- Names and structure: based on [Ijwi-ry-Ikirundi-AI/burundi-geo-data](https://github.com/Ijwi-ry-Ikirundi-AI/burundi-geo-data), which states the data is open for personal, educational and commercial use. Corrections were made using the boundaries below.
- Boundaries and coordinates: [Burundi administrative boundaries (COD-AB), version v02, on HDX](https://data.humdata.org/dataset/cod-ab-bdi), source IGEBU and OCHA, under Creative Commons Attribution for Intergovernmental Organisations (CC BY-IGO). Simplified and rounded for this map.
- Population: 2024 census, province level.
- `former-areas.json`: computed from the 2016 boundaries of the same HDX dataset (CC BY-IGO).
- `water.json` and `roads.json`: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), from Humanitarian OpenStreetMap Team exports and Overpass, under the [Open Database License (ODbL)](https://opendatacommons.org/licenses/odbl/).

## Licences

This project is free to use, including for commercial purposes, as long as you give credit.

| Files | Licence | What you must do |
|---|---|---|
| `index.html`, `i18n.js`, `burundi-geo.json`, `burundi-geo.geojson`, `burundi-geo.csv`, `former-areas.json`, `burundi.py`, `burundi-m`, `burundi-m.cmd`, `burundi.mjs`, `pyproject.toml`, `dart/`, `tools/` | [CC BY 3.0 IGO](https://creativecommons.org/licenses/by/3.0/igo/), see [LICENSE](LICENSE) | Give credit, link to the licence and say if you made changes. For the data, also credit IGEBU, OCHA (via HDX) and the original data project. |
| `water.json`, `roads.json` | [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) | Credit OpenStreetMap contributors. Share adapted versions of the data under ODbL. |
