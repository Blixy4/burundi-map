#!/usr/bin/env python3
"""Burundi administrative areas: command-line tool (burundi-m) and Python module.

Needs only Python 3.8 or later. No packages to install.

Find a place by name (asks you when the name is ambiguous):

    burundi-m locate Nyanza
    burundi-m locate -c Nyanza            only communes
    burundi-m locate -cl Mwimbiro         only collines
    burundi-m locate -q Mukaza            only quartiers (hoods)
    burundi-m locate -p Gitega            only provinces
    burundi-m locate -z Gitega            only zones
    burundi-m locate Nyanza --in Burunga  only places inside Burunga
    burundi-m locate -c Nyanza -f         also show the old communes it replaces

Find the places that hold a GPS position:

    burundi-m locate -3.3822 29.3644

Browse:

    burundi-m provinces
    burundi-m communes Gitega
    burundi-m zones Gitega
    burundi-m collines BH-C01-Z01
    burundi-m search Bisinde
    burundi-m info BH-C01-Z01-H01
    burundi-m former Bubanza

Add --json to any command for machine-readable output. Use -h for help.
(Without installing, use "python burundi.py" instead of "burundi-m".)

As a module:

    import burundi
    b = burundi.load()
    print(b.locate(-3.3822, 29.3644))

The data comes from burundi-geo.json next to this script. If that file is
missing, it is downloaded from GitHub once and kept in ~/.burundi-map.
Use --update to download it again, or --file / --url to choose another.

Licence: CC BY 3.0 IGO, like the data. Credit: Blixy4, IGEBU, OCHA (HDX).
"""
import argparse
import json
import os
import sys
import unicodedata
import urllib.request

REPO = "https://raw.githubusercontent.com/Blixy4/burundi-map/main/"
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(os.path.expanduser("~"), ".burundi-map")
LEVELS = ("province", "commune", "zone", "colline")
CHILD_KEY = {"province": "communes", "commune": "zones", "zone": "hills_neighborhoods"}
# A quartier is stored as a colline whose name starts with "Quartier".
KINDS = ("province", "commune", "zone", "colline", "quartier")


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


class Burundi:
    def __init__(self, data):
        self.data = data
        self.items = []  # (level, node, path) for every area
        for p in data["provinces"]:
            self._add("province", p, [])
        self.by_id = {n["id"]: (lv, n, path) for lv, n, path in self.items}

    def _add(self, level, node, path):
        self.items.append((level, node, path))
        key = CHILD_KEY.get(level)
        if key:
            for child in node.get(key, []):
                self._add(LEVELS[LEVELS.index(level) + 1], child, path + [node])

    def find(self, text, level=None):
        """Areas whose id equals text, or whose name matches it."""
        text = str(text).strip()
        if text.upper() in self.by_id:
            lv, n, path = self.by_id[text.upper()]
            return [(lv, n, path)] if level in (None, lv) else []
        key = norm(text)
        return [
            (lv, n, path)
            for lv, n, path in self.items
            if norm(n["name"]) == key and level in (None, lv)
        ]

    def search(self, text):
        """Areas whose name contains text."""
        key = norm(text)
        return [(lv, n, path) for lv, n, path in self.items if key and key in norm(n["name"])]

    def lookup(self, text, kinds=None, within=None):
        """Areas that a user means by a name or an id.

        kinds: limit to some of KINDS (None for all).
        within: only areas inside an area with this name or id.
        Returns (matches, exact). When nothing matches the whole name,
        it falls back to names that contain the text and exact is False.
        """
        text = str(text).strip()
        key = norm(text)
        if not key:
            return [], True

        def allowed(lv, n, path):
            if kinds and kind_of(lv, n) not in kinds:
                return False
            if within:
                w = norm(within)
                return any(norm(a["name"]) == w or a["id"].upper() == within.upper() for a in path)
            return True

        if text.upper() in self.by_id:
            hit = self.by_id[text.upper()]
            return ([hit] if allowed(*hit) else []), True
        exact = [it for it in self.items if key in name_keys(it[0], it[1]) and allowed(*it)]
        if exact:
            return exact, True
        partial = [
            it
            for it in self.items
            if any(key in k for k in name_keys(it[0], it[1])) and allowed(*it)
        ]
        return partial, False

    def locate(self, lat, lon):
        """The chain province > commune > zone > colline that holds the point.

        Returns a list of nodes, from province down to the deepest area that
        contains the point. An empty list means the point is outside Burundi.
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

    def label(self, level, node, path):
        names = [p["name"] for p in path] + [node["name"]]
        return "%-10s %-16s %s" % (kind_of(level, node), node["id"], " > ".join(names))


# ---------------------------------------------------------------- loading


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


# ---------------------------------------------------------------- output


def brief(level, node, path):
    out = {"level": kind_of(level, node), "id": node["id"], "name": node["name"]}
    if path:
        out["parent_id"] = path[-1]["id"]
        out["path"] = [p["name"] for p in path]
    c = node.get("center")
    if c:
        out["latitude"], out["longitude"] = c["latitude"], c["longitude"]
    if level == "province":
        out["capital"] = node.get("capital")
        pop = node.get("stats", {}).get("population")
        if pop:
            out["population"], out["population_year"] = pop["value"], pop["year"]
    return out


def emit(args, rows, text_lines):
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        for line in text_lines:
            print(line)


def pick_one(b, text, level):
    found = b.find(text, level)
    if not found:
        sys.exit("No %s found for %r. Try: burundi-m locate %s" % (level or "area", text, text))
    if len(found) > 1:
        lines = "\n".join("  " + b.label(*f) for f in found)
        sys.exit("%r matches %d areas. Use the id:\n%s" % (text, len(found), lines))
    return found[0]


def children(b, text, level, args):
    lv, node, path = pick_one(b, text, level)
    key = CHILD_KEY[lv]
    kids = node.get(key, [])
    sub = LEVELS[LEVELS.index(lv) + 1]
    rows = [brief(sub, k, path + [node]) for k in kids]
    emit(args, rows, ["%-16s %s" % (k["id"], k["name"]) for k in kids])


# ---------------------------------------------------------------- commands


def cmd_provinces(b, args):
    rows = [brief(lv, n, p) for lv, n, p in b.items if lv == "province"]
    lines = [
        "%-4s %-12s %-10s %12s" % (r["id"], r["name"], r.get("capital") or "", format(r.get("population", 0), ","))
        for r in rows
    ]
    emit(args, rows, lines)


def cmd_communes(b, args):
    if args.name:
        children(b, args.name, "province", args)
    else:
        rows = [brief(lv, n, p) for lv, n, p in b.items if lv == "commune"]
        emit(args, rows, ["%-8s %-14s %s" % (r["id"], r["name"], r["path"][0]) for r in rows])


def cmd_zones(b, args):
    children(b, args.name, "commune", args)


def cmd_collines(b, args):
    children(b, args.name, "zone", args)


def cmd_search(b, args):
    found = b.search(args.text)
    rows = [brief(*f) for f in found]
    emit(args, rows, [b.label(*f) for f in found] or ["Nothing found."])


def cmd_info(b, args):
    lv, node, path = pick_one(b, args.name, None)
    info = brief(lv, node, path)
    key = CHILD_KEY.get(lv)
    if key:
        info["children"] = len(node.get(key, []))
    emit(args, info, ["%s: %s" % (k, v) for k, v in info.items()])


def ask(prompt, count, allow_words=()):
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
        for i, w in enumerate(allow_words):
            if answer == w or (len(answer) >= 2 and w.startswith(answer)):
                return i
        print("Type a number from 1 to %d, or press Enter to cancel." % count)
    return None


def choose(b, matches, query, args):
    """Narrow several matches to one by asking, when a person is at the keyboard."""
    if len(matches) == 1:
        return matches[0]
    interactive = sys.stdin.isatty() and sys.stdout.isatty() and not args.json
    if not interactive:
        rows = [brief(*m) for m in matches]
        if args.json:
            print(json.dumps(rows, ensure_ascii=False, indent=2))
        else:
            print("%r matches %d areas. Narrow it with -p, -c, -z, -cl, -q, --in or an id:" % (query, len(matches)))
            for m in matches:
                print("  " + b.label(*m))
        sys.exit(2)

    kinds = [k for k in KINDS if any(kind_of(m[0], m[1]) == k for m in matches)]
    if len(kinds) > 1:
        print('"%s" could be:' % query)
        for i, k in enumerate(kinds, 1):
            same = [m for m in matches if kind_of(m[0], m[1]) == k]
            detail = same[0][1]["name"] + " (" + " > ".join(a["name"] for a in same[0][2]) + ")" if len(same) == 1 and same[0][2] else (
                "%d places" % len(same) if len(same) > 1 else same[0][1]["name"]
            )
            print("  %d) %-9s %s" % (i, k, detail))
        i = ask("Which one? (number, or Enter to cancel) ", len(kinds), kinds)
        if i is None:
            sys.exit(1)
        matches = [m for m in matches if kind_of(m[0], m[1]) == kinds[i]]
        if len(matches) == 1:
            return matches[0]

    print('"%s" matches %d %ss:' % (query, len(matches), kind_of(matches[0][0], matches[0][1])))
    for i, m in enumerate(matches, 1):
        print("  %2d) %-16s %s" % (i, m[1]["id"], " > ".join([a["name"] for a in m[2]] + [m[1]["name"]])))
    i = ask("Which one? (number, or Enter to cancel) ", len(matches))
    if i is None:
        sys.exit(1)
    return matches[i]


def map_link(lat, lon):
    return "https://www.openstreetmap.org/?mlat=%s&mlon=%s#map=13/%s/%s" % (lat, lon, lat, lon)


def former_of(former, level, node):
    """Former communes (for a commune) or former provinces (for a province) that
    overlap this area. Returns None for zones and collines, which are not tracked."""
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


def show_place(b, match, args):
    lv, node, path = match
    info = brief(lv, node, path)
    c = node["center"]
    info["map"] = map_link(c["latitude"], c["longitude"])
    old = None
    if args.former:
        old = former_of(load_former(args.former_file, args.update), lv, node)
        info["formerly"] = old
    key = CHILD_KEY.get(lv)
    if key:
        info["children"] = len(node.get(key, []))
    if args.json:
        print(json.dumps(info, ensure_ascii=False, indent=2))
        return
    kind = kind_of(lv, node)
    print("%s (%s)" % (node["name"], kind))
    print("  id         %s" % node["id"])
    if path:
        print("  in         %s" % " > ".join(a["name"] for a in path))
    print("  center     %s, %s" % (c["latitude"], c["longitude"]))
    if lv == "province":
        print("  capital    %s" % node.get("capital"))
        pop = node.get("stats", {}).get("population")
        if pop:
            print("  population %s (census %s)" % (format(pop["value"], ","), pop["year"]))
    if key:
        print("  contains   %d %s" % (len(node.get(key, [])), {"province": "communes", "commune": "zones", "zone": "collines and quartiers"}[lv]))
    print("  map        %s" % info["map"])
    if args.former:
        if old is None:
            print("  formerly   not tracked below commune level")
        elif lv == "commune":
            for o in old:
                print("  formerly   %s (%s): %d%% of the old area is here" % (o["name"], o["former_province"], round(o["share"] * 100)))
        else:
            print("  formerly   " + ", ".join("%s (%d former commune%s)" % (o["name"], o["communes"], "" if o["communes"] == 1 else "s") for o in old))


def as_point(terms):
    if len(terms) == 2:
        try:
            return float(terms[0]), float(terms[1])
        except ValueError:
            return None
    return None


def cmd_locate(b, args):
    if not args.terms:
        sys.exit("Give a place name or a latitude and longitude. Example: burundi-m locate Nyanza")
    point = as_point(args.terms)
    if point:
        lat, lon = point
        chain = b.locate(lat, lon)
        if not chain:
            sys.exit("The point %s, %s is outside Burundi." % (lat, lon))
        rows = [brief(LEVELS[i], n, chain[:i]) for i, n in enumerate(chain)]
        lines = [
            "%-10s %-16s %s" % (kind_of(LEVELS[i], n), n["id"], n["name"]) for i, n in enumerate(chain)
        ]
        if len(chain) < 4:
            lines.append("(no named %s covers this exact point)" % LEVELS[len(chain)])
        emit(args, rows, lines)
        return

    query = " ".join(args.terms)
    kinds = [k for k, on in (("province", args.p), ("commune", args.c), ("zone", args.z),
                             ("colline", args.cl), ("quartier", args.q)) if on]
    matches, exact = b.lookup(query, kinds or None, args.within)
    if not matches:
        wanted = " or ".join(kinds) if kinds else "area"
        where = " inside %s" % args.within if args.within else ""
        msg = "No %s found for %r%s." % (wanted, query, where)
        other, _ = b.lookup(query, None, args.within) if kinds else ([], True)
        if other:
            msg += " It exists as: " + "; ".join(
                "%s %s (%s)" % (kind_of(lv, n), n["name"], " > ".join(a["name"] for a in p)) for lv, n, p in other[:4]
            )
            msg += ". Drop the flag, or use the matching one."
        else:
            msg += " Try: burundi-m search %s" % query
        sys.exit(msg)
    if not exact and not args.json:
        print("No exact match for %r. Names that contain it:" % query)
    show_place(b, choose(b, matches, query, args), args)


def cmd_former(b, args):
    former = load_former(args.former_file, args.update)
    key = norm(args.name)
    hits = [c for c in former["former_communes"] if norm(c["name"]) == key]
    prov = [p for p in former["former_provinces"] if norm(p["name"]) == key]
    if not hits and not prov:
        sys.exit("No former commune or province named %r." % args.name)
    rows = hits + prov
    lines = []
    for c in hits:
        lines.append("Former commune %s (former province %s) is now in:" % (c["name"], c["former_province"]))
        for n in c["now"]:
            lines.append("  %-8s %-14s %3d%% of the old area" % (n["id"], n["name"], round(n["share"] * 100)))
    for p in prov:
        lines.append("Former province %s reaches:" % p["name"])
        for n in p["now"]:
            lines.append("  %-4s %-12s %d former communes" % (n["id"], n["name"], n["communes"]))
    emit(args, rows, lines)


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    # Options that work before or after the command: burundi-m --json locate X
    # and burundi-m locate X --json both do the same. Defaults are suppressed
    # on the command side so a value given before the command is kept.
    def common(parser, suppress):
        d = argparse.SUPPRESS if suppress else None
        parser.add_argument("--file", default=d, help="path to burundi-geo.json")
        parser.add_argument("--url", default=d, help="URL of burundi-geo.json")
        parser.add_argument("--former-file", default=d, help="path to former-areas.json")
        parser.add_argument("--update", action="store_true", default=argparse.SUPPRESS if suppress else False,
                            help="download the data again (replaces the saved copy)")
        parser.add_argument("--json", action="store_true", default=argparse.SUPPRESS if suppress else False,
                            help="print JSON")

    ap = argparse.ArgumentParser(
        prog="burundi-m",
        description="Burundi provinces, communes, zones, collines and quartiers.",
    )
    common(ap, False)
    sub = ap.add_subparsers(dest="cmd", metavar="command")

    def add(name, help_text):
        p = sub.add_parser(name, help=help_text, description=help_text)
        common(p, True)
        return p

    add("provinces", "list the 5 provinces").set_defaults(fn=cmd_provinces)
    s = add("communes", "list the communes of a province, or all 42")
    s.add_argument("name", nargs="?")
    s.set_defaults(fn=cmd_communes)
    s = add("zones", "list the zones of a commune")
    s.add_argument("name", help="commune name or id")
    s.set_defaults(fn=cmd_zones)
    s = add("collines", "list the collines and quartiers of a zone")
    s.add_argument("name", help="zone id (names repeat, so the id is safer)")
    s.set_defaults(fn=cmd_collines)
    s = add("search", "find areas by part of a name")
    s.add_argument("text")
    s.set_defaults(fn=cmd_search)
    s = add("info", "details of one area by id or exact name")
    s.add_argument("name")
    s.set_defaults(fn=cmd_info)
    s = add("locate", "find a place by name, or the areas that hold a latitude and longitude")
    s.add_argument("terms", nargs="*", help="a name, an id, or: latitude longitude")
    s.add_argument("-p", action="store_true", help="only provinces")
    s.add_argument("-c", action="store_true", help="only communes")
    s.add_argument("-z", action="store_true", help="only zones")
    s.add_argument("-cl", action="store_true", help="only collines")
    s.add_argument("-q", action="store_true", help="only quartiers (hoods)")
    s.add_argument("-f", "--former", action="store_true", help="also show the former communes or provinces this area replaces")
    s.add_argument("--in", dest="within", metavar="PLACE", help="only places inside this province, commune or zone")
    s.set_defaults(fn=cmd_locate)
    s = add("former", "where a former (pre-2025) commune or province is now")
    s.add_argument("name")
    s.set_defaults(fn=cmd_former)

    args = ap.parse_args(argv)
    if args.cmd is None:
        ap.print_help()
        return
    try:
        b = load(args.file, args.url, args.update)
    except (OSError, ValueError) as e:
        sys.exit("Could not read the data: %s" % e)
    args.fn(b, args)


if __name__ == "__main__":
    main()
