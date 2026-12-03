# burundi-m: command-line guide

`burundi-m` finds and explores Burundi's provinces, communes, zones, collines and quartiers. It needs only Python 3.8 or later.

- [Install](#install)
- [The grammar](#the-grammar)
- [Flag reference](#flag-reference)
- [Commands](#commands)
- [When a name matches several places](#when-a-name-matches-several-places)
- [Output formats](#output-formats)
- [Exit codes](#exit-codes)
- [Scripting recipes](#scripting-recipes)
- [Troubleshooting](#troubleshooting)

## Install

The recommended way is pipx, which installs the command in its own isolated space and avoids the `error: externally-managed-environment` that pip gives on Debian, Ubuntu, Mint and other systems whose Python is managed by the system:

```
pipx install burundi-m
```

Install pipx once if you do not have it:

| System | Install pipx |
|---|---|
| Debian, Ubuntu, Mint | `sudo apt install pipx`, then `pipx ensurepath` |
| macOS | `brew install pipx`, then `pipx ensurepath` |
| Windows | `python -m pip install --user pipx`, then `python -m pipx ensurepath` |

Close and reopen the terminal after `ensurepath`. Upgrade later with `pipx upgrade burundi-m`.

Plain pip also works where the system allows it (Windows, or inside a virtual environment): `pip install burundi-m`. On a system that blocks it, use pipx, or make a virtual environment with `python3 -m venv ~/burundi-env` and run `~/burundi-env/bin/pip install burundi-m`. Avoid `--break-system-packages`.

The package comes from [PyPI](https://pypi.org/project/burundi-m/). To get the newest code instead, use `pipx install git+https://github.com/Blixy4/burundi-map` (or `pip install git+...`). Or download the repository and run `pip install .` from its folder. Without installing, run `python burundi.py` from the repository folder instead.

After changing the code, reinstall with `pip install . --force-reinstall --no-deps`.

The first run downloads `burundi-geo.json` (5.6 MB) and keeps a copy in `~/.burundi-map`. If the file sits next to `burundi.py` (a repository checkout), that copy is used and nothing is downloaded. Add `--update` to download the data again.

**Windows:** if `burundi-m` is "not recognized", pip's Scripts folder is not on your PATH. Run `python -m burundi` instead, or add `%APPDATA%\Python\Python3xx\Scripts` to your PATH and open a new window.

## The grammar

Every command follows one pattern:

```
burundi-m  COMMAND  [WHAT]  [SELECT]  [SHOW]  [OUTPUT]
```

| Part | Meaning | Examples |
|---|---|---|
| `COMMAND` | What to do. | `locate`, `list`, `search`, `near`, `former`, `stats` |
| `WHAT` | The place, name, level or position the command works on. | `Nyanza`, `communes`, `-3.38 29.36` |
| `SELECT` | Which kind of place, and where. | `-c`, `-cl`, `--in Gitega` |
| `SHOW` | Extra detail to include. | `-f`, `-l`, `-t --depth 2` |
| `OUTPUT` | How the result is printed. | `--format json`, `--limit 10`, `--count` |

Rules that always hold:

1. **Global options work anywhere.** `--format`, `--json`, `--file`, `--url`, `--former-file` and `--update` can come before or after the command.
2. **Kind flags narrow, they never change the question.** `-p -c -z -cl -q` limit a search to those kinds. You can combine them: `search Gitega -p -c`.
3. **Names ignore case, accents and punctuation.** `mukaza`, `Mukaza` and `MUKAZA!` are the same. A quartier also matches without its "Quartier" prefix.
4. **An id always works where a name works.** `BR-C05` is the commune Nyanza.
5. **Exact beats partial.** If a name matches a place exactly, only exact matches are used. Otherwise names that contain the text are used, and a note says so.
6. **Nothing is guessed.** If a name still matches several places, you are asked (at a keyboard) or the command stops with exit code 2 (in a script).
7. **Data goes to stdout, notes and errors go to stderr.** Pipes and redirects only ever receive the result.
8. **`locate` is the default command.** `burundi-m -c Nyanza -t` means `burundi-m locate -c Nyanza -t`, and `burundi-m -3.38 29.36` locates a position. Anything that is not a command name (or a help flag) is treated as the start of a `locate`.
9. **Output is stable.** Rows are ordered by id unless you ask for `--sort`.

## Flag reference

### Kind flags (locate, search, near, stats)

| Flag | Long form | Selects |
|---|---|---|
| `-p` | `--province` | provinces |
| `-c` | `--commune` | communes |
| `-z` | `--zone` | zones |
| `-cl` | `--colline` | collines |
| `-q` | `--quartier` | quartiers (hoods). A quartier is stored as a colline whose name starts with "Quartier". |

### Where

| Flag | Meaning |
|---|---|
| `--in PLACE` | Only places inside this province, commune or zone. `PLACE` is a name or an id. |

### What to show (locate)

| Flag | Meaning |
|---|---|
| `-f`, `--former` | The former (pre-2025) communes or provinces the place replaces. Shown only when you ask. |
| `-l`, `--list` | What the place directly contains. |
| `-t`, `-tree`, `--tree` | Everything below the place, as a tree. |
| `--depth N` | With `-t`: only N levels below the place. |
| `--ascii` | With `-t`: plain characters instead of line-drawing characters. |
| `--all` | Every match, no questions. |
| `--pick N` | The Nth match (as numbered in the ambiguity list), no questions. |

### Output

| Flag | Meaning |
|---|---|
| `--format text\|json\|csv\|geojson` | Output format. Default `text`. |
| `--json` | Same as `--format json`. |
| `--limit N` | At most N results (`list`, `search`). `near` uses `-n N`. |
| `--count` | Print only the number of results (`list`, `search`). |
| `--sort id\|name\|population` | Order for `list`. Population works for provinces and communes. |

### Data source

| Flag | Meaning |
|---|---|
| `--file PATH` | Read this `burundi-geo.json`. |
| `--url URL` | Read `burundi-geo.json` from this URL. |
| `--former-file PATH` | Read this `former-areas.json`. |
| `--update` | Download the data again and replace the saved copy. |

### Other

| Flag | Meaning |
|---|---|
| `-h`, `--help` | Help for the command (`burundi-m locate -h`). |
| `--version` | Print the version. |

## Commands

### locate

Find one place by name, id or GPS position.

```
burundi-m locate PLACE      [selection] [show] [output]
burundi-m locate LAT LON                        [output]
```

With a name or id it prints a card:

```
$ burundi-m locate -c Nyanza -f
Nyanza (commune)
  id         BR-C05
  in         Burunga
  center     -4.2645, 29.6256
  contains   13 zones
  map        https://www.openstreetmap.org/?mlat=-4.2645&mlon=29.6256#map=13/-4.2645/29.6256
  formerly   Mabanda (Makamba): 99% of the old area is here
  formerly   Nyanza-Lac (Makamba): 100% of the old area is here
  formerly   Vugizo (Makamba): 100% of the old area is here
```

The card always has `id`, `in` (the parents), `center` and `map`. Provinces add `capital`. Provinces and communes add `population`. Provinces, communes and zones add `contains`. `formerly` appears only with `-f`; below commune level it says the area is not tracked.

`-l` lists the direct children and `-t` draws the whole subtree:

```
$ burundi-m locate -z Mukungu --in BR-C05 -t
Mukungu [BR-C05-Z10]
├── Mukimba [BR-C05-Z10-H01]
├── Mukungu [BR-C05-Z10-H02]
├── Rimbo [BR-C05-Z10-H03]
└── Rubindi [BR-C05-Z10-H04]

4 areas below Mukungu.
```

A province tree is long (Butanyerera has 900 areas), so use `--depth 2`.

With a latitude and longitude it prints the areas that hold the point, from province down to the smallest:

```
$ burundi-m locate -3.3822 29.3644
LEVEL     ID              NAME
province  BJ              Bujumbura
commune   BJ-C09          Mukaza
zone      BJ-C09-Z03      Mukaza
quartier  BJ-C09-Z03-H03  Quartier Mukaza
```

If a point is inside Burundi but no named colline covers it, the last line says so. A point outside Burundi exits with code 1. Kind flags and `--in` are ignored for points, and a note says so.

### list

List every area of one level.

```
burundi-m list LEVEL [--in PLACE] [--sort ...] [--limit N] [--count] [--format ...]
```

`LEVEL` is `provinces`, `communes`, `zones`, `collines` or `quartiers`.

```
$ burundi-m list provinces --sort population
ID  NAME         CAPITAL    POPULATION
BJ  Bujumbura    Bujumbura   3,353,555
BT  Butanyerera  Ngozi       2,530,206
...
```

Shortcuts: `burundi-m communes GT` is the same as `burundi-m list communes --in GT`. The same works for `provinces`, `zones`, `collines` and `quartiers`.

`--in` and the shortcut place accept provinces, communes and zones only. If a name is both (such as Nyanza, a commune and a zone), use the id.

### search

Find areas whose name contains some text.

```
burundi-m search TEXT [selection] [--exact] [--limit N] [--count] [--format ...]
```

```
$ burundi-m search Bisinde
LEVEL    ID              PATH
zone     BH-C01-Z01      Buhumuza > Butaganzwa > Bisinde
colline  BH-C01-Z01-H01  Buhumuza > Butaganzwa > Bisinde > Bisinde
```

`--exact` requires the whole name to match. Exit code 1 if nothing is found.

### near

The areas closest to a GPS position, nearest first.

```
burundi-m near LAT LON    [selection] [-n N] [--radius KM] [--format ...]
burundi-m near PLACE      [selection] [-n N] [--radius KM] [--format ...]
```

With a place name or id, the position is that place's centre point (and the place itself is left out of the results). For example `burundi-m near BJ-C09 -q` gives the quartiers closest to the centre of the commune Mukaza (a name that matches several places asks which one you mean).

Distance is measured from the position to each area's centre point, in kilometres, along the Earth's surface. `DIR` is the compass direction from your position to the area (N, NE, E, SE, S, SW, W, NW). By default only collines and quartiers are considered; pass kind flags to change that. The default is 5 results.

```
$ burundi-m near -3.3822 29.3644 -n 3
  KM  DIR  LEVEL     ID              PATH
0.67  NE   quartier  BJ-C09-Z03-H06  Bujumbura > Mukaza > Mukaza > Quartier Rohero
0.78  S    quartier  BJ-C09-Z03-H03  Bujumbura > Mukaza > Mukaza > Quartier Mukaza
1.08  NE   quartier  BJ-C09-Z02-H01  Bujumbura > Mukaza > Bwiza > Quartier Bwiza
```

The nearest centre is not always the area that contains the point. For that, use `locate LAT LON`.

### former

Where the former (pre-2025) communes and provinces are now.

```
burundi-m former [NAME] [--format text|json|csv]
```

Without a name it lists all 119 former communes. With a name it shows one former commune or province:

```
$ burundi-m former Nyanza-Lac
Former commune Nyanza-Lac (former province Makamba) is now in:
  BR-C05   Nyanza         100% of the old area
```

Shares come from overlaying the 2016 boundaries on the present ones. Shares under 5% are left out. `geojson` is not available for this command (exit code 2).

### stats

Counts and population.

```
burundi-m stats [PLACE] [kind flags] [--format text|json|csv]
```

```
$ burundi-m stats
ID  PROVINCE     COMMUNES  ZONES  COLLINES  QUARTIERS  POPULATION   SHARE
BH  Buhumuza            7     64       501          8   2,052,261   16.6%
...
    TOTAL              42    451      2808        236  12,332,788  100.0%

Population: 2024 census.
```

With a place it shows that place's counts. Population is known for provinces and communes (a commune also shows its share of its province); zones and collines say so.

## When a name matches several places

Matches are decided in this order:

1. An id that matches exactly.
2. Names that equal the text exactly.
3. If there are none, names that contain the text (with a note on stderr).

Then, if more than one place is left:

| Situation | What happens |
|---|---|
| At a keyboard, text output | First asks which **kind** (if several), then which **place**. Enter cancels (exit code 1). |
| In a script, pipe, or with `--format` json/csv/geojson | Lists the matches on stderr and exits with code 2. Nothing is printed to stdout. |
| `--all` | Shows every match. |
| `--pick N` | Shows match number N (numbering as in the stderr list). |

To skip questions, add a kind flag (`-c`), a container (`--in Burunga`) or use the id.

## Output formats

| Format | Use |
|---|---|
| `text` | For people. Default. |
| `json` | A list of records, or one record when exactly one place was found. |
| `csv` | One row per area, with a header. Lists are joined with ` > `. |
| `geojson` | A FeatureCollection with each area's boundary. |

Every JSON and CSV record has `id`, `level`, `name`, `path`, `parent_id`, `latitude`, `longitude`. Provinces add `capital`. Provinces and communes add `population` and `population_year`. `near` adds `distance_km` and `direction`. `locate` adds `map`, and `children_count` where it applies; `-f` adds `formerly`; `-l` adds `children`; `-t` adds a nested `tree`.

Text output is meant for reading and may change between versions. JSON, CSV and GeoJSON are stable.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Success. |
| 1 | Nothing found, or you cancelled a question. |
| 2 | Usage error, or a name that is ambiguous and there is no keyboard to ask. |
| 3 | The data could not be loaded. |

## Scripting recipes

Count the collines in a commune:

```
burundi-m collines BR-C05 --count
```

The commune holding a position, as a plain id (Python):

```python
import json, subprocess
out = subprocess.run(["burundi-m", "locate", "-3.3822", "29.3644", "--json"], capture_output=True, text=True)
areas = json.loads(out.stdout)
print([a["id"] for a in areas if a["level"] == "commune"])
```

Export a commune with its boundary for QGIS:

```
burundi-m locate -c Nyanza --format geojson > nyanza.geojson
```

Every commune as a CSV:

```
burundi-m list communes --format csv > communes.csv
```

Shut up and test whether a place exists:

```
burundi-m locate -c Mabanda > /dev/null 2>&1 && echo found
```

## Troubleshooting

| Problem | Fix |
|---|---|
| `burundi-m` is not recognized (Windows) | Use `python -m burundi`, or add pip's Scripts folder to PATH and open a new window. |
| `unrecognized arguments` | Run the command's help, for example `burundi-m locate -h`. |
| The names look out of date | `burundi-m --update provinces` downloads the data again. |
| Garbled accents on Windows | Use Windows Terminal, or run `chcp 65001` first. |
