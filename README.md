# Burundi Map

**Created and maintained by [Blixy4](https://github.com/Blixy4).**

**[View the live map](https://blixy4.github.io/burundi-map/)**

Interactive map of Burundi's new administrative structure: 5 provinces, 42 communes, 451 zones and 3,044 collines and quartiers. The interface is available in English, French and Kirundi.

## Files

| File | Purpose |
|---|---|
| `burundi-geo.json` | Names, IDs, population and coordinates. The map is drawn from this file. |
| `water.json` | Lakes and rivers. |
| `roads.json` | National roads (RN1 to RN22 and RN24). |
| `index.html` | The map. |
| `i18n.js` | Interface text in the three languages. |
| `LICENSE` | Licence terms. |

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

## Map layers

Both layers are off by default. Tick their boxes to show them.

- **Lakes and rivers:** from OpenStreetMap, clipped to Burundi and simplified.
- **National roads:** OpenStreetMap ways tagged RN1 to RN24 (no RN23 was tagged). Lines may have gaps.

## Sources

- Names and structure: based on [Ijwi-ry-Ikirundi-AI/burundi-geo-data](https://github.com/Ijwi-ry-Ikirundi-AI/burundi-geo-data), which states the data is open for personal, educational and commercial use. Corrections were made using the boundaries below.
- Boundaries and coordinates: [Burundi administrative boundaries (COD-AB), version v02, on HDX](https://data.humdata.org/dataset/cod-ab-bdi), source IGEBU and OCHA, under Creative Commons Attribution for Intergovernmental Organisations (CC BY-IGO). Simplified and rounded for this map.
- Population: 2024 census, province level.
- `water.json` and `roads.json`: © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), from Humanitarian OpenStreetMap Team exports and Overpass, under the [Open Database License (ODbL)](https://opendatacommons.org/licenses/odbl/).

## Licences

This project is free to use, including for commercial purposes, as long as you give credit.

| Files | Licence | What you must do |
|---|---|---|
| `index.html`, `i18n.js`, `burundi-geo.json` | [CC BY 3.0 IGO](https://creativecommons.org/licenses/by/3.0/igo/), see [LICENSE](LICENSE) | Give credit, link to the licence and say if you made changes. For the data, also credit IGEBU, OCHA (via HDX) and the original data project. |
| `water.json`, `roads.json` | [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) | Credit OpenStreetMap contributors. Share adapted versions of the data under ODbL. |
