# Burundi Map

**Created and maintained by [Blixy4](https://github.com/Blixy4).**

[![PyPI](https://img.shields.io/pypi/v/burundi-m)](https://pypi.org/project/burundi-m/) [![pub.dev](https://img.shields.io/pub/v/burundi_geo)](https://pub.dev/packages/burundi_geo) [![Licence](https://img.shields.io/badge/licence-CC%20BY%203.0%20IGO-blue)](LICENSE)

**[View the live map](https://blixy4.github.io/burundi-map/)**

Interactive map and open data for Burundi's new administrative structure, in English, French and Kirundi. One dataset, five ways to use it: a web map, a command-line tool, GeoJSON and CSV exports, and libraries for Python, JavaScript and Dart.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/map-provinces-dark.svg">
  <img alt="Burundi's 5 provinces with their 2024 census population" src="docs/images/map-provinces.svg">
</picture>

## At a glance

| | |
|---|---|
| Provinces | 5 (Buhumuza, Bujumbura, Burunga, Butanyerera, Gitega) |
| Communes | 42 |
| Zones | 451 |
| Collines and quartiers | 3,044 (2,808 collines and 236 quartiers) |
| Population | 12,332,788 (preliminary 2024 census), for provinces and communes |
| Former communes | 119 (pre-2025), each mapped to where it is now |
| Largest commune | Ntahangwa, Bujumbura (927,907 residents) |
| Smallest commune | Butaganzwa, Buhumuza (109,813 residents) |
| Languages | English, French, Kirundi |
| Licence | CC BY 3.0 IGO (data from OpenStreetMap under ODbL) |

## Pictures

Communes shaded by population (the same data as the map, drawn by [`tools/build_images.py`](tools/build_images.py)):

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/map-communes-dark.svg">
  <img alt="Burundi's communes shaded by 2024 census population" src="docs/images/map-communes.svg">
</picture>

The terminal tool, with real output:

![burundi-m locate -c Nyanza -f](docs/images/cli-locate.svg)

![burundi-m locate -z Mukungu --in BR-C05 -t](docs/images/cli-tree.svg)

![burundi-m near -3.3822 29.3644 -n 3](docs/images/cli-near.svg)

![burundi-m stats](docs/images/cli-stats.svg)

## What you can do

| I want to... | Use |
|---|---|
| Look at the map | [blixy4.github.io/burundi-map](https://blixy4.github.io/burundi-map/) |
| Find a place or a GPS position from the terminal | `burundi-m`, see [Quick start](#quick-start) |
| Use the data in QGIS, Excel or a database | `burundi-geo.geojson`, `burundi-geo.csv` |
| Use the data in an app or a script | [`burundi-geo.json`](docs/data.md), or the [Python, JavaScript and Dart libraries](docs/libraries.md) |
| Find where an old commune is now | `burundi-m former Bisoro`, or `former-areas.json` |

## Quick start

Install (needs Python 3.8 or later, nothing else):

```
pip install burundi-m
```

(or the newest code from GitHub: `pip install git+https://github.com/Blixy4/burundi-map`). Then:

```
burundi-m locate Nyanza                  find a place by name (asks if ambiguous)
burundi-m locate -c Nyanza -f -l         the commune, its former communes, what it contains
burundi-m locate -3.3822 29.3644         which areas hold a GPS position
burundi-m list communes --in GT          the communes of a province
burundi-m near -3.3822 29.3644 -n 3      the 3 closest areas
burundi-m stats                          counts and population per province
```

Every command follows the same pattern, `burundi-m COMMAND [WHAT] [SELECT] [SHOW] [OUTPUT]`, and uses the same flags everywhere:

| Flag | Meaning |
|---|---|
| `-p` `-c` `-z` `-cl` `-q` | provinces, communes, zones, collines, quartiers |
| `--in PLACE` | only inside this province, commune or zone |
| `-f` | former communes (pre-2025) |
| `-l` / `-t` | list children / draw a tree (`--depth N`, `--ascii`) |
| `--format text\|json\|csv\|geojson`, `--json` | output format |
| `-h` | help |

Exit codes: 0 ok, 1 nothing found, 2 usage error or ambiguous name in a script, 3 data error.

The full guide, with every command, output and recipe, is [docs/cli.md](docs/cli.md).

## Documentation

| Guide | Contents |
|---|---|
| [docs/cli.md](docs/cli.md) | The `burundi-m` command: grammar, flags, commands, output, exit codes, recipes. |
| [docs/data.md](docs/data.md) | The data files, ids, schema, exports, former communes, sources, licences. |
| [docs/libraries.md](docs/libraries.md) | Python, JavaScript and Dart usage. |
| [docs/development.md](docs/development.md) | Rebuilding exports and images, validating, tests, release checklist. |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How to report a problem or send a change. |
| [CHANGELOG.md](CHANGELOG.md) | What changed in each version. |

## Files

| File | Purpose |
|---|---|
| `burundi-geo.json` | Names, ids, population and coordinates. The map is drawn from this file. |
| `burundi-geo.geojson` | The same areas as GeoJSON, for QGIS, Leaflet and Mapbox. |
| `burundi-geo.csv` | One row per area, for spreadsheets and databases. |
| `former-areas.json` | Where each of the 119 former communes is now. |
| `water.json`, `roads.json` | Lakes, rivers and national roads (off by default on the map). |
| `index.html`, `i18n.js` | The map and its English, French and Kirundi text. |
| `burundi.py`, `burundi-m`, `burundi-m.cmd`, `pyproject.toml` | The command-line tool and its launchers. |
| `burundi.mjs` | JavaScript module. |
| `dart/` | Dart and Flutter package `burundi_geo`. |
| `docs/images/` | The pictures in this README (SVG). |
| `tools/`, `tests/` | Scripts that rebuild exports and images, check the data, and run the tests. |

## Read the data without installing anything

```
curl -O https://raw.githubusercontent.com/Blixy4/burundi-map/main/burundi-geo.json
```

```python
import json, urllib.request

url = "https://raw.githubusercontent.com/Blixy4/burundi-map/main/burundi-geo.json"
data = json.load(urllib.request.urlopen(url))
for p in data["provinces"]:
    print(p["name"], p["stats"]["population"]["value"])
```

More examples (PowerShell, `jq`, JavaScript) and the schema are in [docs/data.md](docs/data.md).

## Accuracy

Boundaries are simplified for display. Do not use them for surveying or legal purposes.

## Sources

Names and structure are based on [Ijwi-ry-Ikirundi-AI/burundi-geo-data](https://github.com/Ijwi-ry-Ikirundi-AI/burundi-geo-data). Boundaries come from IGEBU and OCHA via [HDX](https://data.humdata.org/dataset/cod-ab-bdi). Population (provinces and communes) is from the preliminary 2024 census. Lakes, rivers and roads are from OpenStreetMap. Details are in [docs/data.md](docs/data.md#sources).

## Licences

Free to use, including commercially, as long as you give credit.

| Files | Licence |
|---|---|
| Everything except the two files below | [CC BY 3.0 IGO](https://creativecommons.org/licenses/by/3.0/igo/), see [LICENSE](LICENSE). Credit Blixy4, IGEBU, OCHA (via HDX) and the original data project. |
| `water.json`, `roads.json` | [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Credit OpenStreetMap contributors and share adapted data under ODbL. |

To cite this project, see [CITATION.cff](CITATION.cff).
