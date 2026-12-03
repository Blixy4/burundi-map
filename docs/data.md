# Data guide

## Files

| File | Purpose |
|---|---|
| `burundi-geo.json` | The master data: names, ids, centres, boundaries, province statistics. Everything else is built from it or reads it. |
| `burundi-geo.geojson` | One GeoJSON feature per area, for QGIS, Leaflet, Mapbox and similar tools. |
| `burundi-geo.csv` | One row per area, for spreadsheets and databases. |
| `former-areas.json` | Where each of the 119 former communes (and 18 former provinces) is now. |
| `water.json` | Lakes and rivers (OpenStreetMap). |
| `roads.json` | National roads RN1 to RN24 (OpenStreetMap). |

Read any of them straight from GitHub, with no key or sign-up:

```
https://raw.githubusercontent.com/Blixy4/burundi-map/main/burundi-geo.json
```

## Read the data

Python:

```python
import json, urllib.request

url = "https://raw.githubusercontent.com/Blixy4/burundi-map/main/burundi-geo.json"
data = json.load(urllib.request.urlopen(url))
for p in data["provinces"]:
    print(p["name"], p["stats"]["population"]["value"])
```

PowerShell (the communes of one province):

```powershell
$d = Invoke-RestMethod https://raw.githubusercontent.com/Blixy4/burundi-map/main/burundi-geo.json
($d.provinces | Where-Object name -eq "Gitega").communes.name
```

`jq`:

```
curl -s https://raw.githubusercontent.com/Blixy4/burundi-map/main/burundi-geo.json | jq '.provinces[].name'
```

JavaScript:

```js
const url = "https://raw.githubusercontent.com/Blixy4/burundi-map/main/burundi-geo.json";
const data = await (await fetch(url)).json();
console.log(data.provinces.map(p => p.name));
```

## burundi-geo.json

The structure is nested: provinces, communes, zones, then `hills_neighborhoods` (collines and quartiers).

```json
{
  "id": "BH-C01-Z01-H01",
  "name": "Bisinde",
  "center": { "latitude": -3.501, "longitude": 30.1932 },
  "boundary": [[[[30.0, -3.0], [30.1, -3.0], [30.1, -3.1], [30.0, -3.0]]]]
}
```

The boundary above is shortened.

| Field | On | Meaning |
|---|---|---|
| `id` | all | Province code, then numbers (see below). |
| `name` | all | The name as used in the official structure. |
| `center` | all | A point inside the area, WGS84 decimal degrees. |
| `boundary` | all | A list of polygons. Each polygon is a list of rings (outer ring first, then holes). Each point is `[longitude, latitude]`, as in GeoJSON `MultiPolygon`. |
| `capital` | provinces | The provincial capital. |
| `stats` | provinces | `communes`, `zones`, `hills_neighborhoods` counts and `population {value, year}`. |
| `stats` | communes | `population {value, year}` only. |
| `communes`, `zones`, `hills_neighborhoods` | parents | The children. |
| `unnamed_areas` | some communes | Shapes without a named entry (protected areas and similar), lists of polygons under `zones` and `hills_neighborhoods`. |

### Ids

```
BH            province    (BH Buhumuza, BJ Bujumbura, BR Burunga, BT Butanyerera, GT Gitega)
BH-C01        commune     number within the province
BH-C01-Z01    zone        number within the commune
BH-C01-Z01-H01  colline or quartier, number within the zone
```

An id starts with its parent's id, so the parent is always the id without its last part. Numbers follow the order in the file. They are stable within a release but may change if areas are added, so store names with ids if you need to survive a data update.

### Collines and quartiers

Both are stored as `hills_neighborhoods`. A quartier is an entry whose name starts with "Quartier" (236 of 3,044; the other 2,808 are collines).

### Counts (2024 structure)

5 provinces, 42 communes, 451 zones, 3,044 collines and quartiers, 3,542 named areas in total. Total population 12,332,788 (2024 census). Population is given for provinces and communes; zones and collines have none. The commune figures are the preliminary results of the 2024 census (RGPHAE 2024, Decree 100/032 of 27 March 2025), read from [citypopulation.de](https://www.citypopulation.de/en/burundi/admin) which credits ISTEEBU. The communes of each province add up exactly to the province total, and `tools/validate.py` checks it. The file also carries a top-level `population_note`.

## burundi-geo.geojson

One feature per area (3,542 named areas), plus 22 shapes with no named entry, marked `unnamed_zone_area` and `unnamed_colline_area` in `level`. Geometry is `MultiPolygon`. `level` is `province`, `commune`, `zone` or `colline`; quartiers are marked `colline` here, so tell them apart by the "Quartier" name prefix.

Properties: `id`, `level`, `name`, `parent_id`, `latitude`, `longitude`, `population` and `population_year` (provinces and communes), and for provinces `capital`.

A few shapes (39 of 3,564) have tiny geometry flaws left over from simplification. GIS programs repair them (QGIS: Fix geometries; Python: `shapely.make_valid`).

## burundi-geo.csv

Columns: `id, level, name, parent_id, province, commune, zone, latitude, longitude, population, population_year`. Population is filled for provinces and communes.

## former-areas.json

```json
{
  "former_communes": [
    { "name": "Nyanza-Lac", "former_province": "Makamba",
      "now": [ { "id": "BR-C05", "name": "Nyanza", "share": 1.0 } ] }
  ],
  "former_provinces": [
    { "name": "Makamba", "now": [ { "id": "BR", "name": "Burunga", "communes": 3 } ] }
  ]
}
```

`share` is the part of the old commune (0 to 1) that lies in the present commune. Shares under 5% are left out, so they may add up to a little less than 1. The figures come from overlaying the 2016 boundaries on the present ones, so they are approximate.

## Layers

- **water.json:** lakes and rivers from OpenStreetMap, clipped to Burundi and simplified.
- **roads.json:** OpenStreetMap ways tagged RN1 to RN24 (no RN23 was tagged). Lines may have gaps.

Both are off by default on the map.

## Accuracy

Boundaries are simplified and coordinates rounded for display. Do not use them for surveying, legal boundaries or land titles. Names follow the official structure; if you find an error, open an issue.

## Sources

- Names and structure: based on [Ijwi-ry-Ikirundi-AI/burundi-geo-data](https://github.com/Ijwi-ry-Ikirundi-AI/burundi-geo-data), which states the data is open for personal, educational and commercial use. Corrections were made using the boundaries below.
- Boundaries and coordinates: [Burundi administrative boundaries (COD-AB), version v02, on HDX](https://data.humdata.org/dataset/cod-ab-bdi), source IGEBU and OCHA, under CC BY-IGO. Simplified and rounded.
- Population: 2024 census (preliminary), provinces and communes. Figures read from [citypopulation.de](https://www.citypopulation.de/en/burundi/admin), which credits ISTEEBU; legal basis: Decree 100/032 of 27 March 2025.
- `former-areas.json`: computed from the 2016 boundaries of the same HDX dataset.
- `water.json`, `roads.json`: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), under the [ODbL](https://opendatacommons.org/licenses/odbl/).

## Licences

| Files | Licence | What you must do |
|---|---|---|
| Everything except `water.json` and `roads.json` | [CC BY 3.0 IGO](https://creativecommons.org/licenses/by/3.0/igo/), see [LICENSE](../LICENSE) | Give credit, link to the licence and say if you made changes. For the data, also credit IGEBU, OCHA (via HDX) and the original data project. |
| `water.json`, `roads.json` | [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) | Credit OpenStreetMap contributors. Share adapted versions under ODbL. |

Suggested credit: "Burundi Map by Blixy4, data from IGEBU and OCHA (HDX), CC BY 3.0 IGO." See also [CITATION.cff](../CITATION.cff).
