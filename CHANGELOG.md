# Changelog

## 1.0.1 (2026-12-02)

### Map
- A detail card for the selected province, commune, zone or colline: ID, where it is, centre coordinates, residents and share of Burundi, what it contains.
- Buttons on the card: copy ID, coordinates, link or terminal command; open in OpenStreetMap or Google Maps; download the area as GeoJSON.
- Links such as `#BR-C05-Z10-H01` open straight on that place.

### Documentation
- README with pictures (maps in light and dark, terminal examples), an "At a glance" table and full links, so the PyPI and pub.dev pages show them.
- `tools/build_images.py` rebuilds the pictures (`docs/images/`, SVG and PNG).
- Install help for Linux systems that block `pip install` (`externally-managed-environment`): use pipx or a virtual environment.
- Examples that use a commune name shared with a zone now use its ID (`--in BR-C05`).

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
