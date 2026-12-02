# Changelog

## 1.0.0 (2026-12-02)

- Interactive map in English, French and Kirundi, drawn from `burundi-geo.json`.
- `burundi-geo.json`: 5 provinces, 42 communes, 451 zones, 3,044 collines, with coordinates and the 2024 population per province.
- `water.json` (lakes and rivers) and `roads.json` (national roads RN1 to RN24), both off by default on the map.
- `burundi-geo.geojson` and `burundi-geo.csv` exports for GIS tools, spreadsheets and databases.
- `former-areas.json`: where each of the 119 former communes is now.
- `burundi-m`: command-line tool. `locate` finds a place by name (asks when ambiguous; flags `-p -c -z -cl -q`, `--in`, and `-f` to show the former communes an area replaces) or by GPS position. Install with `pip install git+https://github.com/Blixy4/burundi-map`.
- `burundi.mjs`: the same lookups for JavaScript.
- `dart/`: Dart and Flutter package `burundi_geo`.
- `tools/validate.py` and a GitHub check that runs on every push.
