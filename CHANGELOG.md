# Changelog

## 1.0.0 (2026-12-02)

First release.

### Data
- `burundi-geo.json`: 5 provinces, 42 communes, 451 zones, 3,044 collines and quartiers, with coordinates and the 2024 census population (preliminary) per province and per commune. The communes of each province add up to its total.
- `burundi-geo.geojson` and `burundi-geo.csv` exports for GIS tools, spreadsheets and databases.
- `former-areas.json`: where each of the 119 former communes and 18 former provinces is now.
- `water.json` (lakes and rivers) and `roads.json` (national roads RN1 to RN24), off by default on the map.

### Map
- Interactive map in English, French and Kirundi.

### burundi-m (command line and Python module)
- Commands: `locate`, `list` (with shortcuts `provinces`, `communes`, `zones`, `collines`, `quartiers`), `search`, `near`, `former`, `stats`. `info` is an alias of `locate`.
- One grammar: global options anywhere, kind flags `-p -c -z -cl -q`, `--in`, show flags `-f -l -t --depth --ascii`, output flags `--format text|json|csv|geojson`, `--json`, `--limit`, `--count`, `--sort`.
- Ambiguous names ask at a keyboard, and stop with exit code 2 in scripts; `--all` and `--pick N` skip the question.
- Exit codes: 0 ok, 1 nothing found or cancelled, 2 usage error or ambiguous, 3 data error.
- `--version`, `--file`, `--url`, `--former-file`, `--update`.
- Install with `pip install git+https://github.com/Blixy4/burundi-map`.

### Libraries
- `burundi.mjs` for JavaScript, `dart/` package `burundi_geo` for Dart and Flutter.

### Tooling and documentation
- `tools/validate.py`, `tools/build_exports.py`, tests in `tests/`, and a GitHub check that runs on every push.
- Guides in `docs/`: command line, data, libraries, development. `CONTRIBUTING.md`, `CITATION.cff`.
