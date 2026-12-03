#!/usr/bin/env python3
"""burundi-m: find and explore Burundi's provinces, communes, zones, collines
and quartiers. Command-line tool and Python module in one file.

Needs only Python 3.8 or later. No packages to install.

    burundi-m <command> [what] [selection flags] [output flags]
    burundi-m <place> [flags]        same as: burundi-m locate <place> [flags]

    locate   find one place by name, id or GPS position
    list     list every area of one level
    search   find areas by part of a name
    near     the areas closest to a GPS position
    former   where the old (pre-2025) communes and provinces went
    stats    counts and population

Examples:

    burundi-m locate Nyanza
    burundi-m locate -c Nyanza -f -t
    burundi-m locate -3.3822 29.3644
    burundi-m list communes --in Gitega
    burundi-m near -3.3822 29.3644 --radius 3
    burundi-m stats

Run "burundi-m <command> -h" for the options of a command. The full guide is
docs/cli.md in the repository: https://github.com/Blixy4/burundi-map

As a Python module:

    import burundi
    b = burundi.load()
    print([area["name"] for area in b.locate(-3.3822, 29.3644)])

The data comes from burundi-geo.json next to this file. If it is missing, it
is downloaded from GitHub once and kept in ~/.burundi-map.

Licence: CC BY 3.0 IGO, like the data. Credit: Blixy4, IGEBU, OCHA (HDX).
"""
import argparse
import csv
import io
import json
import math
import os
import sys
import unicodedata
import urllib.request

__version__ = "1.0.1"

REPO = "https://raw.githubusercontent.com/Blixy4/burundi-map/main/"
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(os.path.expanduser("~"), ".burundi-map")

LEVELS = ("province", "commune", "zone", "colline")
CHILD_KEY = {"province": "communes", "commune": "zones", "zone": "hills_neighborhoods"}
# A quartier is stored as a colline whose name starts with "Quartier".
KINDS = ("province", "commune", "zone", "colline", "quartier")
PLURAL = {
    "province": "provinces",
    "commune": "communes",
    "zone": "zones",
    "colline": "collines",
    "quartier": "quartiers",
}
SINGULAR = {v: k for k, v in PLURAL.items()}
FORMATS = ("text", "json", "csv", "geojson")

# Exit codes (documented in docs/cli.md).
OK, NOT_FOUND, USAGE, NO_DATA = 0, 1, 2, 3


# ======================================================================
# Names and geometry
# ======================================================================


def norm(text):
    """Lower case, no accents, no punctuation, so 'Mukaza' matches 'mukaza'."""
    text = unicodedata.normalize("NFKD", str(text))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return "".join(ch for ch in text.lower() if ch.isalnum())


def kind_of(level, node):
    """The level, with quartiers told apart from collines."""
    if level == "colline" and norm(node["name"]).startswith("quartier"):
        return "quartier"
    return level


def name_keys(level, node):
    """Normalised names a user may type for this area."""
    keys = {norm(node["name"])}
    if kind_of(level, node) == "quartier":
        keys.add(norm(node["name"])[len("quartier"):])  # "Mukaza" for "Quartier Mukaza"
    return keys


def _ring_contains(ring, lon, lat):
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def _bbox(boundary):
    xs = []
    ys = []
    for polygon in boundary:
        for x, y in polygon[0]:
            xs.append(x)
            ys.append(y)
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def contains(node, lon, lat):
    """True if the point lies inside the node's boundary (holes respected)."""
    box = node.get("_bbox")
    if box is None:
        box = node["_bbox"] = _bbox(node["boundary"]) or (0, 0, -1, -1)
    if lon < box[0] or lon > box[2] or lat < box[1] or lat > box[3]:
        return False
    for polygon in node["boundary"]:
        if _ring_contains(polygon[0], lon, lat) and not any(
            _ring_contains(hole, lon, lat) for hole in polygon[1:]
        ):
            return True
    return False


def distance_km(lat1, lon1, lat2, lon2):
    """Great-circle distance in kilometres (haversine)."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(a))


def compass(lat1, lon1, lat2, lon2):
    """Eight-point compass direction from the first point to the second."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    bearing = (math.degrees(math.atan2(y, x)) + 360) % 360
    return ("N", "NE", "E", "SE", "S", "SW", "W", "NW")[int((bearing + 22.5) // 45) % 8]


# ======================================================================
# The data model
# ======================================================================
# A "match" is a tuple (level, node, path): the level name, the JSON node,
# and the list of ancestor nodes from the province down.


class Burundi:
    def __init__(self, data):
        self.data = data
        self.items = []  # every area, parents before children
        for p in data["provinces"]:
            self._add("province", p, [])
        self.by_id = {n["id"]: (lv, n, path) for lv, n, path in self.items}

    def _add(self, level, node, path):
        self.items.append((level, node, path))
        key = CHILD_KEY.get(level)
        if key:
            for child in node.get(key, []):
                self._add(LEVELS[LEVELS.index(level) + 1], child, path + [node])

    # ---- finding ------------------------------------------------------

    @staticmethod
    def inside(match, place_id):
        """True if the match lies below the area with this id."""
        return any(a["id"] == place_id for a in match[2])

    def find(self, text, level=None):
        """Areas whose id equals text, or whose name matches it exactly."""
        text = str(text).strip()
        if text.upper() in self.by_id:
            hit = self.by_id[text.upper()]
            return [hit] if level in (None, hit[0]) else []
        key = norm(text)
        return [it for it in self.items if norm(it[1]["name"]) == key and level in (None, it[0])]

    def search(self, text, kinds=None, within=None, exact=False):
        """Areas whose name contains text (or equals it, with exact=True)."""
        key = norm(text)
        if not key:
            return []
        out = []
        for it in self.items:
            if kinds and kind_of(it[0], it[1]) not in kinds:
                continue
            if within and not self.inside(it, within):
                continue
            keys = name_keys(it[0], it[1])
            if (key in keys) if exact else any(key in k for k in keys):
                out.append(it)
        return out

    def lookup(self, text, kinds=None, within=None):
        """Areas a person means by a name or an id.

        Returns (matches, exact). When nothing matches the whole name it
        falls back to names that contain the text, and exact is False.
        """
        text = str(text).strip()
        if text.upper() in self.by_id:
            hit = self.by_id[text.upper()]
            ok = (not kinds or kind_of(hit[0], hit[1]) in kinds) and (not within or self.inside(hit, within))
            return ([hit] if ok else []), True
        exact = self.search(text, kinds, within, exact=True)
        if exact:
            return exact, True
        return self.search(text, kinds, within), False

    def locate(self, lat, lon):
        """The nodes that hold a point, from province down to the deepest match.

        An empty list means the point is outside Burundi.
        """
        chain = []
        level_nodes = self.data["provinces"]
        for level in LEVELS:
            hit = next((n for n in level_nodes if contains(n, lon, lat)), None)
            if hit is None:
                break
            chain.append(hit)
            level_nodes = hit.get(CHILD_KEY.get(level, ""), [])
        return chain

    def locate_matches(self, lat, lon):
        chain = self.locate(lat, lon)
        return [(LEVELS[i], n, chain[:i]) for i, n in enumerate(chain)]

    def near(self, lat, lon, kinds=None, within=None, radius=None, limit=None):
        """Areas ordered by distance from a point to their centre.

        Returns a list of (distance_km, direction, match).
        """
        rows = []
        for it in self.items:
            if kinds and kind_of(it[0], it[1]) not in kinds:
                continue
            if within and not self.inside(it, within):
                continue
            c = it[1]["center"]
            d = distance_km(lat, lon, c["latitude"], c["longitude"])
            if radius is None or d <= radius:
                rows.append((d, compass(lat, lon, c["latitude"], c["longitude"]), it))
        rows.sort(key=lambda r: (r[0], r[2][1]["id"]))
        return rows[:limit] if limit else rows

    # ---- walking down -------------------------------------------------

    @staticmethod
    def children(match):
        level, node, path = match
        key = CHILD_KEY.get(level)
        if not key:
            return []
        sub = LEVELS[LEVELS.index(level) + 1]
        return [(sub, k, path + [node]) for k in node.get(key, [])]

    def descendants(self, match, depth=None):
        """(depth, match) for everything below an area, in tree order."""
        out = []

        def walk(m, d):
            if depth is not None and d > depth:
                return
            for child in self.children(m):
                out.append((d, child))
                walk(child, d + 1)

        walk(match, 1)
        return out

    def counts(self, match=None):
        """How many communes, zones, collines and quartiers are in an area
        (or in the whole country when match is None)."""
        c = {"communes": 0, "zones": 0, "collines": 0, "quartiers": 0}
        for it in self.items:
            if match is not None and not self.inside(it, match[1]["id"]):
                continue
            kind = kind_of(it[0], it[1])
            if kind != "province":
                c[PLURAL[kind]] += 1
        return c


# ======================================================================
# Loading data
# ======================================================================


def read_json(source):
    if source.startswith(("http://", "https://")):
        with urllib.request.urlopen(source, timeout=60) as r:
            return json.loads(r.read().decode("utf-8"))
    with open(source, encoding="utf-8") as f:
        return json.load(f)


def read_data_file(name, update=False):
    """name from the script folder, else from the cache, else from GitHub."""
    local = os.path.join(HERE, name)
    if os.path.exists(local):
        return read_json(local)
    cached = os.path.join(CACHE, name)
    if os.path.exists(cached) and not update:
        return read_json(cached)
    with urllib.request.urlopen(REPO + name, timeout=120) as r:
        raw = r.read()
    data = json.loads(raw.decode("utf-8"))
    try:
        os.makedirs(CACHE, exist_ok=True)
        tmp = cached + ".part"
        with open(tmp, "wb") as f:
            f.write(raw)
        os.replace(tmp, cached)
    except OSError:
        pass  # no cache is fine, the data is already loaded
    return data


def load(file=None, url=None, update=False):
    """Load burundi-geo.json from a file, a URL, the script folder, or GitHub."""
    if file:
        return Burundi(read_json(file))
    if url:
        return Burundi(read_json(url))
    return Burundi(read_data_file("burundi-geo.json", update))


def load_former(file=None, update=False):
    return read_json(file) if file else read_data_file("former-areas.json", update)


# ======================================================================
# Records and output formats
# ======================================================================


def die(message, code=NOT_FOUND):
    print("burundi-m: " + message, file=sys.stderr)
    sys.exit(code)


def note(message):
    print(message, file=sys.stderr)


def path_text(match):
    return " > ".join([p["name"] for p in match[2]] + [match[1]["name"]])


def label(match):
    return "%-9s %-16s %s" % (kind_of(match[0], match[1]), match[1]["id"], path_text(match))


def record(match, extra=None):
    """The facts about one area, as a dict (the JSON and CSV shape)."""
    level, node, path = match
    out = {"id": node["id"], "level": kind_of(level, node), "name": node["name"]}
    out["path"] = [p["name"] for p in path] + [node["name"]]
    out["parent_id"] = path[-1]["id"] if path else ""
    c = node["center"]
    out["latitude"], out["longitude"] = c["latitude"], c["longitude"]
    if level == "province":
        out["capital"] = node.get("capital")
    pop = node.get("stats", {}).get("population")
    if pop:
        out["population"], out["population_year"] = pop["value"], pop["year"]
    if extra:
        out.update(extra)
    return out


def table(headers, rows, right=()):
    """Plain text table. Columns listed in `right` (by index) are right aligned."""
    cells = [list(map(str, headers))] + [list(map(str, r)) for r in rows]
    widths = [max(len(r[i]) for r in cells) for i in range(len(headers))]
    lines = []
    for r in cells:
        line = "  ".join(c.rjust(widths[i]) if i in right else c.ljust(widths[i]) for i, c in enumerate(r))
        lines.append(line.rstrip())
    return lines


def write_csv(rows):
    """CSV text for a list of flat dicts (lists are joined with ' > ')."""
    fields = []
    for r in rows:
        for k in r:
            if k not in fields:
                fields.append(k)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow({k: (" > ".join(v) if isinstance(v, list) else v) for k, v in r.items()})
    sys.stdout.write(buf.getvalue())


def geojson_feature(match, extra=None):
    rec = record(match, extra)
    rec["path"] = " > ".join(rec["path"])
    return {
        "type": "Feature",
        "properties": rec,
        "geometry": {"type": "MultiPolygon", "coordinates": match[1]["boundary"]},
    }


def write_geojson(features):
    json.dump({"type": "FeatureCollection", "features": features}, sys.stdout, ensure_ascii=False)
    sys.stdout.write("\n")


def write_json(value):
    print(json.dumps(value, ensure_ascii=False, indent=2))


def need_format(args, allowed):
    if args.format not in allowed:
        die("--format %s is not available for this command (use %s)." % (args.format, ", ".join(allowed)), USAGE)


def emit_matches(args, matches, text_lines, extras=None):
    """Print a list of areas in the chosen format.

    text_lines: the lines to print for the text format.
    extras: optional list of dicts, one per match, with extra fields.
    """
    extras = extras or [None] * len(matches)
    if args.format == "json":
        write_json([record(m, e) for m, e in zip(matches, extras)])
    elif args.format == "csv":
        write_csv([record(m, e) for m, e in zip(matches, extras)])
    elif args.format == "geojson":
        write_geojson([geojson_feature(m, e) for m, e in zip(matches, extras)])
    else:
        for line in text_lines:
            print(line)


# ======================================================================
# Choosing between matches
# ======================================================================


def interactive(args):
    return sys.stdin.isatty() and sys.stdout.isatty() and args.format == "text"


def ask(prompt, count, words=()):
    """Ask for a number from 1 to count. Returns an index, or None to cancel."""
    for _ in range(3):
        try:
            answer = input(prompt).strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            return None
        if answer in ("", "q", "quit", "cancel"):
            return None
        if answer.isdigit() and 1 <= int(answer) <= count:
            return int(answer) - 1
        for i, w in enumerate(words):
            if answer == w or (len(answer) >= 2 and w.startswith(answer)):
                return i
        print("Type a number from 1 to %d, or press Enter to cancel." % count)
    return None


def choose(matches, query, args):
    """Narrow several matches to one. Asks when a person is at the keyboard.

    Without a keyboard (scripts, pipes) it lists the matches on stderr and
    exits with code 2, so a script never gets a silent guess.
    """
    if len(matches) == 1:
        return matches[0]
    if not interactive(args):
        if hasattr(args, "pick"):
            hint = "a kind flag (-p -c -z -cl -q), --in, --pick N or an id"
        else:
            hint = "an id (for example GT or GT-C03)"
        note("%r matches %d areas. Narrow it with %s:" % (query, len(matches), hint))
        for m in matches:
            note("  " + label(m))
        sys.exit(USAGE)

    kinds = [k for k in KINDS if any(kind_of(m[0], m[1]) == k for m in matches)]
    if len(kinds) > 1:
        print('"%s" could be:' % query)
        for i, k in enumerate(kinds, 1):
            same = [m for m in matches if kind_of(m[0], m[1]) == k]
            if len(same) > 1:
                detail = "%d places" % len(same)
            elif same[0][2]:
                detail = "%s (%s)" % (same[0][1]["name"], " > ".join(a["name"] for a in same[0][2]))
            else:
                detail = same[0][1]["name"]
            print("  %d) %-9s %s" % (i, k, detail))
        i = ask("Which one? (number, or Enter to cancel) ", len(kinds), kinds)
        if i is None:
            sys.exit(NOT_FOUND)
        matches = [m for m in matches if kind_of(m[0], m[1]) == kinds[i]]
        if len(matches) == 1:
            return matches[0]

    print('"%s" matches %d %s:' % (query, len(matches), PLURAL[kind_of(matches[0][0], matches[0][1])]))
    for i, m in enumerate(matches, 1):
        print("  %2d) %-16s %s" % (i, m[1]["id"], path_text(m)))
    i = ask("Which one? (number, or Enter to cancel) ", len(matches))
    if i is None:
        sys.exit(NOT_FOUND)
    return matches[i]


def kinds_of(args):
    return tuple(getattr(args, "kinds", None) or ()) or None


def resolve_place(b, text, args, kinds=None, what="place"):
    """One place from a name or an id. Used for PLACE arguments and --in."""
    matches, exact = b.lookup(text, kinds)
    if not matches:
        die("No %s found for %r. Try: burundi-m search %s" % (what, text, text))
    if not exact and args.format == "text":
        note("No exact match for %r. Names that contain it:" % text)
    return choose(matches, text, args)


def within_id(b, args):
    """The id of the --in place, or None."""
    text = getattr(args, "within", None)
    if not text:
        return None
    return resolve_place(b, text, args, ("province", "commune", "zone"), "province, commune or zone for --in")[1]["id"]


# ======================================================================
# Command: locate
# ======================================================================


def as_point(terms):
    if len(terms) == 2:
        try:
            return float(terms[0]), float(terms[1])
        except ValueError:
            return None
    return None


def map_link(lat, lon):
    return "https://www.openstreetmap.org/?mlat=%s&mlon=%s#map=13/%s/%s" % (lat, lon, lat, lon)


def former_of(former, level, node):
    """Former communes (for a commune) or former provinces (for a province)
    that overlap this area. None for zones and collines, which are not tracked."""
    if level == "commune":
        return [
            {"name": c["name"], "former_province": c["former_province"], "share": n["share"]}
            for c in former["former_communes"]
            for n in c["now"]
            if n["id"] == node["id"]
        ]
    if level == "province":
        return [
            {"name": p["name"], "communes": n["communes"]}
            for p in former["former_provinces"]
            for n in p["now"]
            if n["id"] == node["id"]
        ]
    return None


def contains_word(kids):
    """'communes', 'zones' or 'collines and quartiers' for a list of children."""
    lv = kids[0][0]
    return "collines and quartiers" if lv == "colline" else PLURAL[lv]


def tree_lines(b, match, depth, ascii_only):
    """Draw an area and what it contains. Returns (lines, area count)."""
    if ascii_only:
        tee, last, bar, gap = "+-- ", "`-- ", "|   ", "    "
    else:
        tee, last, bar, gap = "├── ", "└── ", "│   ", "    "
    lines = ["%s [%s]" % (match[1]["name"], match[1]["id"])]
    count = [0]

    def walk(m, prefix, left):
        if left == 0:
            return
        kids = b.children(m)
        for i, k in enumerate(kids):
            is_last = i == len(kids) - 1
            count[0] += 1
            lines.append("%s%s%s [%s]" % (prefix, last if is_last else tee, k[1]["name"], k[1]["id"]))
            walk(k, prefix + (gap if is_last else bar), None if left is None else left - 1)

    walk(match, "", depth)
    return lines, count[0]


def tree_json(b, match, depth):
    level, node, path = match
    out = {"id": node["id"], "name": node["name"], "level": kind_of(level, node)}
    kids = b.children(match)
    if kids and depth != 0:
        out["children"] = [tree_json(b, k, None if depth is None else depth - 1) for k in kids]
    return out


def print_card(b, match, args, former):
    level, node, path = match
    c = node["center"]
    print("%s (%s)" % (node["name"], kind_of(level, node)))
    print("  id         %s" % node["id"])
    if path:
        print("  in         %s" % " > ".join(a["name"] for a in path))
    print("  center     %s, %s" % (c["latitude"], c["longitude"]))
    if level == "province":
        print("  capital    %s" % node.get("capital"))
    pop = node.get("stats", {}).get("population")
    if pop:
        print("  population %s (census %s)" % (format(pop["value"], ","), pop["year"]))
    kids = b.children(match)
    if level in CHILD_KEY:
        print("  contains   %d %s" % (len(kids), contains_word(b.children(match) or [(LEVELS[LEVELS.index(level) + 1],)])))
    print("  map        %s" % map_link(c["latitude"], c["longitude"]))
    if args.former:
        if former is None:
            print("  formerly   not tracked below commune level")
        elif level == "commune":
            for o in former:
                print("  formerly   %s (%s): %d%% of the old area is here" % (o["name"], o["former_province"], round(o["share"] * 100)))
        else:
            print("  formerly   " + ", ".join(
                "%s (%d former commune%s)" % (o["name"], o["communes"], "" if o["communes"] == 1 else "s") for o in former))
    if args.list or args.tree:
        if not kids:
            print("\n%s has nothing below it." % node["name"])
        elif args.tree:
            lines, n = tree_lines(b, match, args.depth, args.ascii)
            print()
            for line in lines:
                print(line)
            print("\n%d area%s below %s." % (n, "" if n == 1 else "s", node["name"]))
        else:
            print("\n%s contains %d %s:" % (node["name"], len(kids), contains_word(kids)))
            for k in kids:
                print("  %-16s %s" % (k[1]["id"], k[1]["name"]))


def locate_extras(b, match, args, former):
    """Extra JSON fields for one located place."""
    c = match[1]["center"]
    out = {"map": map_link(c["latitude"], c["longitude"])}
    if match[0] in CHILD_KEY:
        out["children_count"] = len(b.children(match))
    if args.former:
        out["formerly"] = former
    return out


def cmd_locate(b, args):
    if not args.terms:
        die("Give a place name, an id, or a latitude and longitude. Example: burundi-m locate Nyanza", USAGE)

    point = as_point(args.terms)
    if point:
        if args.kinds or args.within:
            note("Note: kind flags and --in are ignored when you give a latitude and longitude.")
        matches = b.locate_matches(*point)
        if not matches:
            die("The point %s, %s is outside Burundi." % point)
        lines = table(["LEVEL", "ID", "NAME"], [(kind_of(m[0], m[1]), m[1]["id"], m[1]["name"]) for m in matches])
        if len(matches) < 4:
            lines.append("(no named %s covers this exact point)" % LEVELS[len(matches)])
        emit_matches(args, matches, lines)
        return

    query = " ".join(args.terms)
    kinds = kinds_of(args)
    within = within_id(b, args)
    matches, exact = b.lookup(query, kinds, within)
    if not matches:
        wanted = " or ".join(kinds) if kinds else "area"
        where = " inside %s" % args.within if args.within else ""
        msg = "No %s found for %r%s." % (wanted, query, where)
        other, _ = b.lookup(query, None, within) if kinds else ([], True)
        if other:
            msg += " It exists as: " + "; ".join(
                "%s %s (%s)" % (kind_of(m[0], m[1]), m[1]["name"], " > ".join(a["name"] for a in m[2])) for m in other[:4])
            msg += ". Drop the flag, or use the matching one."
        else:
            msg += " Try: burundi-m search %s" % query
        die(msg)
    if not exact and args.format == "text":
        note("No exact match for %r. Names that contain it:" % query)

    if args.all:
        chosen = matches
    elif args.pick:
        if not 1 <= args.pick <= len(matches):
            die("--pick %d is out of range: there are %d matches." % (args.pick, len(matches)), USAGE)
        chosen = [matches[args.pick - 1]]
    else:
        chosen = [choose(matches, query, args)]

    former = load_former(args.former_file, args.update) if args.former else None

    def former_for(m):
        return former_of(former, m[0], m[1]) if args.former else None

    if args.format == "text":
        for i, m in enumerate(chosen):
            if i:
                print()
            print_card(b, m, args, former_for(m))
        return

    # Structured formats. -l and -t decide which areas are included.
    if args.format == "json":
        out = []
        for m in chosen:
            rec = record(m, locate_extras(b, m, args, former_for(m)))
            if args.tree:
                rec["tree"] = tree_json(b, m, args.depth)
            elif args.list:
                rec["children"] = [record(k) for k in b.children(m)]
            out.append(rec)
        write_json(out if (args.all or len(out) != 1) else out[0])
        return
    rows = []
    for m in chosen:
        rows.append(m)
        if args.tree:
            rows.extend(k for _, k in b.descendants(m, args.depth))
        elif args.list:
            rows.extend(b.children(m))
    emit_matches(args, rows, [])


# ======================================================================
# Commands: list, search, near
# ======================================================================


def cmd_list(b, args):
    kind = args.level
    within = within_id(b, args)
    if args.place and not within:
        within = resolve_place(b, args.place, args, ("province", "commune", "zone"), "province, commune or zone")[1]["id"]
    rows = [it for it in b.items if kind_of(it[0], it[1]) == kind and (not within or b.inside(it, within))]

    if args.sort == "name":
        rows.sort(key=lambda m: (norm(m[1]["name"]), m[1]["id"]))
    elif args.sort == "population":
        if kind not in ("province", "commune"):
            die("--sort population works only for provinces and communes (population is not known below commune level).", USAGE)
        rows.sort(key=lambda m: (-m[1]["stats"]["population"]["value"], m[1]["id"]))
    if args.limit:
        rows = rows[: args.limit]

    if args.count:
        print(len(rows))
        return
    if kind == "province":
        lines = table(["ID", "NAME", "CAPITAL", "POPULATION"],
                      [(m[1]["id"], m[1]["name"], m[1].get("capital") or "", format(m[1]["stats"]["population"]["value"], ",")) for m in rows],
                      right=(3,))
    elif kind == "commune":
        lines = table(["ID", "NAME", "IN", "POPULATION"],
                      [(m[1]["id"], m[1]["name"], m[2][0]["name"], format(m[1]["stats"]["population"]["value"], ",")) for m in rows],
                      right=(3,))
    else:
        lines = table(["ID", "NAME", "IN"], [(m[1]["id"], m[1]["name"], " > ".join(a["name"] for a in m[2])) for m in rows])
    emit_matches(args, rows, lines if rows else ["Nothing found."])
    if not rows:
        sys.exit(NOT_FOUND)


def cmd_search(b, args):
    rows = b.search(" ".join(args.text), kinds_of(args), within_id(b, args), exact=args.exact)
    if args.limit:
        rows = rows[: args.limit]
    if args.count:
        print(len(rows))
        return
    lines = table(["LEVEL", "ID", "PATH"], [(kind_of(m[0], m[1]), m[1]["id"], path_text(m)) for m in rows])
    emit_matches(args, rows, lines if rows else ["Nothing found."])
    if not rows:
        sys.exit(NOT_FOUND)


def cmd_near(b, args):
    kinds = kinds_of(args) or ("colline", "quartier")
    point = as_point(args.where)
    skip = None
    if point:
        lat, lon = point
    else:
        place = resolve_place(b, " ".join(args.where), args)
        lat, lon = place[1]["center"]["latitude"], place[1]["center"]["longitude"]
        skip = place[1]["id"]
        note("Near the centre of %s (%s), %s, %s" % (place[1]["name"], kind_of(place[0], place[1]), lat, lon))
    rows = b.near(lat, lon, kinds, within_id(b, args), args.radius, (args.limit + 1) if skip else args.limit)
    if skip:
        rows = [r for r in rows if r[2][1]["id"] != skip][: args.limit]
    matches = [r[2] for r in rows]
    extras = [{"distance_km": round(r[0], 2), "direction": r[1]} for r in rows]
    lines = table(["KM", "DIR", "LEVEL", "ID", "PATH"],
                  [("%.2f" % r[0], r[1], kind_of(r[2][0], r[2][1]), r[2][1]["id"], path_text(r[2])) for r in rows],
                  right=(0,))
    emit_matches(args, matches, lines if rows else ["Nothing found."], extras)
    if not rows:
        sys.exit(NOT_FOUND)


# ======================================================================
# Commands: former, stats
# ======================================================================


def cmd_former(b, args):
    need_format(args, ("text", "json", "csv"))
    former = load_former(args.former_file, args.update)
    communes, provinces = former["former_communes"], former["former_provinces"]
    if args.name:
        name = " ".join(args.name)
        key = norm(name)
        hits = [c for c in communes if norm(c["name"]) == key]
        prov = [p for p in provinces if norm(p["name"]) == key]
        if not hits and not prov:
            hits = [c for c in communes if key in norm(c["name"])]
            prov = [p for p in provinces if key in norm(p["name"])]
        if not hits and not prov:
            die("No former commune or province named %r. Try: burundi-m former" % name)
    else:
        hits, prov = communes, []

    if args.format == "json":
        write_json({"former_communes": hits, "former_provinces": prov})
    elif args.format == "csv":
        rows = []
        for c in hits:
            for n in c["now"]:
                rows.append({"kind": "commune", "former_name": c["name"], "former_province": c["former_province"],
                             "now_id": n["id"], "now_name": n["name"], "share": n["share"], "communes": ""})
        for p in prov:
            for n in p["now"]:
                rows.append({"kind": "province", "former_name": p["name"], "former_province": "",
                             "now_id": n["id"], "now_name": n["name"], "share": "", "communes": n["communes"]})
        write_csv(rows)
    elif not args.name:
        for line in table(["FORMER COMMUNE", "FORMER PROVINCE", "NOW IN"],
                          [(c["name"], c["former_province"],
                            "; ".join("%s %s (%d%%)" % (n["id"], n["name"], round(n["share"] * 100)) for n in c["now"]))
                           for c in hits]):
            print(line)
    else:
        for c in hits:
            print("Former commune %s (former province %s) is now in:" % (c["name"], c["former_province"]))
            for n in c["now"]:
                print("  %-8s %-14s %3d%% of the old area" % (n["id"], n["name"], round(n["share"] * 100)))
        for p in prov:
            print("Former province %s reaches:" % p["name"])
            for n in p["now"]:
                print("  %-4s %-12s %d former commune%s" % (n["id"], n["name"], n["communes"], "" if n["communes"] == 1 else "s"))


def cmd_stats(b, args):
    need_format(args, ("text", "json", "csv"))
    total_pop = sum(p["stats"]["population"]["value"] for p in b.data["provinces"])
    year = b.data["provinces"][0]["stats"]["population"]["year"]

    if args.place:
        m = resolve_place(b, " ".join(args.place), args, kinds_of(args))
        row = {"id": m[1]["id"], "name": m[1]["name"], "level": kind_of(m[0], m[1])}
        row.update(b.counts(m))
        pop = m[1].get("stats", {}).get("population")
        if pop:
            row["population"], row["population_year"] = pop["value"], pop["year"]
            row["population_share_percent"] = round(100.0 * pop["value"] / total_pop, 1)
            if m[0] == "commune":
                province_pop = m[2][0]["stats"]["population"]["value"]
                row["province_share_percent"] = round(100.0 * pop["value"] / province_pop, 1)
        if args.format == "json":
            write_json(row)
        elif args.format == "csv":
            write_csv([row])
        else:
            print("%s (%s)" % (row["name"], row["level"]))
            print("  id          %s" % row["id"])
            for k in ("communes", "zones", "collines", "quartiers"):
                if k == "communes" and row["level"] != "province":
                    continue
                print("  %-11s %s" % (k, format(row[k], ",")))
            if "population" in row:
                print("  population  %s (census %s)" % (format(row["population"], ","), row["population_year"]))
                print("  share       %s%% of Burundi" % row["population_share_percent"])
                if "province_share_percent" in row:
                    print("              %s%% of %s" % (row["province_share_percent"], m[2][0]["name"]))
            else:
                print("  population  not available below commune level")
        return

    rows = []
    for p in b.data["provinces"]:
        r = {"id": p["id"], "name": p["name"]}
        r.update(b.counts(b.by_id[p["id"]]))
        r["population"] = p["stats"]["population"]["value"]
        r["population_share_percent"] = round(100.0 * r["population"] / total_pop, 1)
        rows.append(r)
    total = {"id": "", "name": "Burundi"}
    total.update(b.counts())
    total["population"] = total_pop
    total["population_share_percent"] = 100.0
    if args.format == "json":
        write_json({"population_year": year, "provinces": rows, "total": total})
    elif args.format == "csv":
        write_csv(rows + [total])
    else:
        body = [(r["id"], r["name"], r["communes"], r["zones"], r["collines"], r["quartiers"],
                 format(r["population"], ","), "%.1f%%" % r["population_share_percent"]) for r in rows]
        body.append(("", "TOTAL", total["communes"], total["zones"], total["collines"], total["quartiers"],
                     format(total_pop, ","), "100.0%"))
        for line in table(["ID", "PROVINCE", "COMMUNES", "ZONES", "COLLINES", "QUARTIERS", "POPULATION", "SHARE"],
                          body, right=(2, 3, 4, 5, 6, 7)):
            print(line)
        print("\nPopulation: %s census." % year)


# ======================================================================
# The command-line parser
# ======================================================================

EXAMPLES = {
    "main": """\
examples:
  burundi-m locate Nyanza                 find a place by name (asks if ambiguous)
  burundi-m locate -3.3822 29.3644        which areas hold a GPS position
  burundi-m -c Nyanza -t                  "locate" can be left out
  burundi-m list communes --in Gitega     the communes of a province
  burundi-m near -3.3822 29.3644 -n 3     the 3 closest collines or quartiers
  burundi-m stats                         counts and population per province

exit codes: 0 ok, 1 nothing found or cancelled, 2 usage error or an ambiguous
name without a keyboard, 3 data could not be loaded.
guide: https://github.com/Blixy4/burundi-map/blob/main/docs/cli.md
""",
    "locate": """\
examples:
  burundi-m locate Nyanza                 asks which Nyanza you mean
  burundi-m locate -c Nyanza              only the commune
  burundi-m locate -cl Mwimbiro           only collines
  burundi-m locate Mukungu --in BR-C05     only places inside the commune Nyanza
  burundi-m locate -c Nyanza -f           also the former communes it replaces
  burundi-m locate -c Nyanza -l           list what it contains
  burundi-m locate -c Nyanza -t --depth 1 draw a tree, one level deep
  burundi-m locate -3.3822 29.3644        which areas hold a GPS position
  burundi-m locate Nyanza --all           every match, no questions
  burundi-m locate -c Nyanza --format geojson > nyanza.geojson
""",
    "list": """\
levels: provinces, communes, zones, collines, quartiers

examples:
  burundi-m list provinces --sort population
  burundi-m list communes
  burundi-m list zones --in BR-C05
  burundi-m list collines --in BR-C05-Z10
  burundi-m list quartiers --count
""",
    "search": """\
examples:
  burundi-m search Bisinde
  burundi-m search kiny -cl --limit 10
  burundi-m search Gitega --exact -p
""",
    "near": """\
Distances are measured to the centre point of each area, in kilometres.
By default only collines and quartiers (the smallest areas) are considered.

examples:
  burundi-m near -3.3822 29.3644
  burundi-m near Mukaza -q                 the quartiers closest to a place's centre
  burundi-m near -3.3822 29.3644 -n 10 --radius 5
  burundi-m near -3.3822 29.3644 -c -n 3
""",
    "former": """\
examples:
  burundi-m former                      every former commune and where it is now
  burundi-m former Nyanza-Lac
  burundi-m former Bujumbura Rural
  burundi-m former --format csv > former.csv
""",
    "stats": """\
examples:
  burundi-m stats                       one row per province, with a total
  burundi-m stats Gitega -p
  burundi-m stats Nyanza -c --format json
""",
}


def build_parser():
    raw = argparse.RawDescriptionHelpFormatter

    def add_global(group, suppress):
        # Defaults are suppressed on the command side so that a value given
        # before the command is kept: "--json locate X" and "locate X --json"
        # both work.
        d = argparse.SUPPRESS if suppress else None
        group.add_argument("--format", choices=FORMATS, metavar="FORMAT",
                           default=argparse.SUPPRESS if suppress else "text",
                           help="output format: text (default), json, csv or geojson")
        group.add_argument("--json", dest="format", action="store_const", const="json",
                           default=argparse.SUPPRESS, help="same as --format json")
        group.add_argument("--file", default=d, metavar="PATH", help="read this burundi-geo.json")
        group.add_argument("--url", default=d, metavar="URL", help="read burundi-geo.json from this URL")
        group.add_argument("--former-file", default=d, metavar="PATH", help="read this former-areas.json")
        group.add_argument("--update", action="store_true", default=argparse.SUPPRESS if suppress else False,
                           help="download the data again and replace the saved copy")

    ap = argparse.ArgumentParser(
        prog="burundi-m",
        formatter_class=raw,
        description="Find and explore Burundi's provinces, communes, zones, collines and quartiers.",
        epilog=EXAMPLES["main"],
    )
    ap.add_argument("--version", action="version", version="burundi-m %s" % __version__)
    add_global(ap.add_argument_group("global options (work before or after the command)"), False)
    sub = ap.add_subparsers(dest="cmd", metavar="command", title="commands")

    def command(name, summary, examples=None, aliases=()):
        return sub.add_parser(name, help=summary, description=summary, epilog=EXAMPLES.get(examples or name),
                              formatter_class=raw, aliases=list(aliases))

    def finish(p):
        add_global(p.add_argument_group("global options"), True)

    def selection(p, kinds=True, within=True):
        g = p.add_argument_group("selecting places (kind flags can be combined)")
        if kinds:
            g.add_argument("-p", "--province", dest="kinds", action="append_const", const="province", help="provinces")
            g.add_argument("-c", "--commune", dest="kinds", action="append_const", const="commune", help="communes")
            g.add_argument("-z", "--zone", dest="kinds", action="append_const", const="zone", help="zones")
            g.add_argument("-cl", "--colline", dest="kinds", action="append_const", const="colline", help="collines")
            g.add_argument("-q", "--quartier", dest="kinds", action="append_const", const="quartier", help="quartiers (hoods)")
        if within:
            g.add_argument("--in", dest="within", metavar="PLACE",
                           help="only places inside this province, commune or zone (a name or an id)")

    def output(p, limit=False, count=False):
        g = p.add_argument_group("output")
        if limit:
            g.add_argument("--limit", type=int, metavar="N", help="show at most N results")
        if count:
            g.add_argument("--count", action="store_true", help="print only the number of results")

    def sorting(p):
        p.add_argument("--sort", choices=("id", "name", "population"), default="id",
                       help="order: id (default), name, or population (provinces and communes)")

    # locate
    p = command("locate", "Find one place by name, id or GPS position.", aliases=["info"])
    p.add_argument("terms", nargs="*", metavar="PLACE | LAT LON",
                   help="a name, an id such as BR-C05, or a latitude and longitude")
    selection(p)
    g = p.add_argument_group("what to show")
    g.add_argument("-f", "--former", action="store_true", help="the former communes or provinces this area replaces")
    g.add_argument("-l", "--list", action="store_true", help="list what the place directly contains")
    g.add_argument("-t", "-tree", "--tree", dest="tree", action="store_true", help="draw everything below the place as a tree")
    g.add_argument("--depth", type=int, metavar="N", help="with -t: only N levels below the place")
    g.add_argument("--ascii", action="store_true", help="with -t: draw with plain characters")
    g = p.add_argument_group("when a name matches several places")
    g.add_argument("--all", action="store_true", help="show every match, no questions")
    g.add_argument("--pick", type=int, metavar="N", help="choose the Nth match, no questions")
    finish(p)
    p.set_defaults(fn=cmd_locate)

    # list
    p = command("list", "List every area of one level.")
    p.add_argument("level", choices=[PLURAL[k] for k in KINDS], metavar="LEVEL",
                   help="provinces, communes, zones, collines or quartiers")
    selection(p, kinds=False)
    output(p, limit=True, count=True)
    sorting(p)
    finish(p)
    p.set_defaults(fn=cmd_list, shortcut=None)

    # shortcuts: provinces, communes, zones, collines, quartiers
    for kind in KINDS:
        p = command(PLURAL[kind], "Shortcut for: list %s [PLACE]." % PLURAL[kind], examples="list")
        p.add_argument("place", nargs="?", metavar="PLACE",
                       help="only %s inside this place (a name or an id)" % PLURAL[kind])
        output(p, limit=True, count=True)
        sorting(p)
        finish(p)
        p.set_defaults(fn=cmd_list, shortcut=kind)

    # search
    p = command("search", "Find areas by part of a name.")
    p.add_argument("text", nargs="+", metavar="TEXT", help="part of a name")
    selection(p)
    p.add_argument("--exact", action="store_true", help="the whole name must match")
    output(p, limit=True, count=True)
    finish(p)
    p.set_defaults(fn=cmd_search)

    # near
    p = command("near", "The areas closest to a GPS position.")
    p.add_argument("where", nargs="+", metavar="PLACE | LAT LON",
                   help="a place name or id, or a latitude and longitude such as -3.3822 29.3644")
    selection(p)
    g = p.add_argument_group("how many")
    g.add_argument("-n", "--limit", type=int, default=5, metavar="N", help="at most N areas (default 5)")
    g.add_argument("--radius", type=float, metavar="KM", help="only areas whose centre is within KM kilometres")
    finish(p)
    p.set_defaults(fn=cmd_near)

    # former
    p = command("former", "Where the former (pre-2025) communes and provinces are now.")
    p.add_argument("name", nargs="*", metavar="NAME", help="a former commune or province; leave out to list all")
    finish(p)
    p.set_defaults(fn=cmd_former)

    # stats
    p = command("stats", "Counts and population, for the country or for one place.")
    p.add_argument("place", nargs="*", metavar="PLACE", help="a name or an id; leave out for one row per province")
    selection(p, within=False)
    finish(p)
    p.set_defaults(fn=cmd_stats)
    return ap


def prepare(args):
    """Fill in the fields cmd_list expects, whichever spelling was used."""
    if args.fn is cmd_list:
        args.level = args.shortcut or SINGULAR[args.level]
        args.place = getattr(args, "place", None)
        args.within = getattr(args, "within", None)
    return args


COMMANDS = ("locate", "info", "list", "search", "near", "former", "stats") + tuple(PLURAL.values())
VALUE_OPTIONS = ("--format", "--file", "--url", "--former-file")
FLAG_OPTIONS = ("--json", "--update")


def default_command(argv):
    """Make "burundi-m Nyanza -c" mean "burundi-m locate Nyanza -c".

    If the first thing that is not a global option is neither a command nor
    a help flag, the command is assumed to be locate.
    """
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in VALUE_OPTIONS:
            i += 2
        elif a in FLAG_OPTIONS or any(a.startswith(o + "=") for o in VALUE_OPTIONS):
            i += 1
        else:
            break
    if i >= len(argv) or argv[i] in COMMANDS or argv[i] in ("-h", "--help", "--version"):
        return argv
    return argv[:i] + ["locate"] + argv[i:]


def main(argv=None):
    argv = default_command(list(sys.argv[1:] if argv is None else argv))
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = build_parser()
    args, extra = ap.parse_known_args(argv)
    if extra:
        cmd = args.cmd or "locate"
        tip = {
            "provinces": "To see what is inside a place use: burundi-m locate PLACE -l (or -t for a tree). To list a level inside a place use: burundi-m zones PLACE.",
            "list": "To see what is inside a place use: burundi-m locate PLACE -l (or -t for a tree).",
        }.get(cmd if cmd in ("list", "provinces") else ("provinces" if cmd in PLURAL.values() else cmd),
              "Run: burundi-m %s -h" % cmd)
        ap.print_usage(sys.stderr)
        die("unrecognized arguments: %s\n%s" % (" ".join(extra), tip), USAGE)
    if args.cmd is None:
        ap.print_help()
        return OK
    prepare(args)
    try:
        b = load(args.file, args.url, args.update)
    except (OSError, ValueError) as e:
        die("Could not read the data: %s" % e, NO_DATA)
    try:
        args.fn(b, args)
    except BrokenPipeError:
        # Output was cut off, for example by "| head". Not an error.
        try:
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        except (OSError, ValueError):
            pass
    return OK


if __name__ == "__main__":
    sys.exit(main())
