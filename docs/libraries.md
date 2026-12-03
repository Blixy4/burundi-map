# Libraries

The same lookups are available in three languages. All load `burundi-geo.json` and give you name search, point lookup (which areas hold a GPS position) and children of an area.

| Language | File | Needs |
|---|---|---|
| Python | `burundi.py` | Python 3.8+, no packages |
| JavaScript | `burundi.mjs` | Node 18+ or a browser, no packages |
| Dart / Flutter | `dart/` (package `burundi_geo`) | Dart 3+ |

## Python

```python
import burundi

b = burundi.load()                       # from the repository folder, ~/.burundi-map, or GitHub
chain = b.locate(-3.3822, 29.3644)       # province, commune, zone, colline/quartier
print([area["name"] for area in chain])  # ['Bujumbura', 'Mukaza', 'Mukaza', 'Quartier Mukaza']
```

| Call | Returns |
|---|---|
| `burundi.load(file=None, url=None, update=False)` | A `Burundi` object. |
| `b.locate(lat, lon)` | List of area dicts from province down; empty outside Burundi. |
| `b.locate_matches(lat, lon)` | The same as `(level, node, parents)` tuples. |
| `b.find(text, level=None)` | Exact name or id matches. |
| `b.search(text, kinds=None, within=None, exact=False)` | Partial name matches. `kinds` is a tuple of `province`, `commune`, `zone`, `colline`, `quartier`. |
| `b.lookup(text, kinds=None, within=None)` | `(matches, exact)`: the CLI's name rules. |
| `b.near(lat, lon, kinds=None, within=None, radius=None, limit=None)` | `(km, direction, match)` rows, nearest first. |
| `b.children(match)`, `b.descendants(match, depth=None)` | What is below an area. |
| `b.counts(match=None)` | Counts of communes, zones, collines, quartiers. |
| `burundi.norm(text)` | The name normaliser (case, accents, punctuation). |
| `burundi.distance_km(lat1, lon1, lat2, lon2)` | Great-circle distance. |

A match is a tuple `(level, node, parents)`: the level name, the JSON node, and the list of ancestor nodes.

The command-line tool is the same file: `burundi.main(["locate", "Nyanza"])` runs a command and returns its exit code.

## JavaScript

```js
import { load } from "./burundi.mjs";

const b = await load();
console.log(b.locate(-3.3822, 29.3644).map(area => area.name));
```

Methods: `locate(lat, lon)`, `find(name)`, `search(text)`, `children(name)`. Run `node burundi.mjs Nyanza` for a small command line.

## Dart and Flutter

```dart
final geo = await BurundiGeo.fetch();
final chain = geo.locate(-3.3822, 29.3644);
print(chain.map((a) => a.name).join(' > '));
```

Typed classes `Area` (with `population` for provinces and communes), `Province`, `BurundiGeo` and `FormerAreas`; `locate`, `find`, `search`, `byId`; `fetch()` for the network and `fromString()` for app assets. See [`dart/README.md`](../dart/README.md).
