#!/usr/bin/env python3
"""Check the data files. Exits with 1 and prints every problem found.

    python tools/validate.py

Run it before each commit. GitHub runs it on every push too (see
.github/workflows/validate.yml).
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import burundi  # noqa: E402

LAT = (-4.6, -2.2)
LON = (28.9, 30.95)
ID = {
    "province": re.compile(r"^[A-Z]{2}$"),
    "commune": re.compile(r"^[A-Z]{2}-C\d{2}$"),
    "zone": re.compile(r"^[A-Z]{2}-C\d{2}-Z\d{2,3}$"),
    "colline": re.compile(r"^[A-Z]{2}-C\d{2}-Z\d{2,3}-H\d{2,3}$"),
}
problems = []


def bad(msg):
    problems.append(msg)


def check_boundary(label, boundary):
    if not isinstance(boundary, list) or not boundary:
        return bad("%s: empty boundary" % label)
    for poly in boundary:
        for ring in poly:
            if len(ring) < 4:
                bad("%s: ring with fewer than 4 points" % label)
            elif ring[0] != ring[-1]:
                bad("%s: ring is not closed" % label)
            for x, y in ring:
                if not (LON[0] <= x <= LON[1] and LAT[0] <= y <= LAT[1]):
                    bad("%s: point %s,%s is outside Burundi" % (label, x, y))
                    break


def main():
    with open(os.path.join(ROOT, "burundi-geo.json"), encoding="utf-8") as f:
        data = json.load(f)
    b = burundi.Burundi(data)

    seen = set()
    counts = {k: 0 for k in ID}
    for level, node, path in b.items:
        nid = node["id"]
        counts[level] += 1
        if nid in seen:
            bad("duplicate id %s" % nid)
        seen.add(nid)
        if not ID[level].match(nid):
            bad("%s: id does not look like a %s id" % (nid, level))
        if path and not nid.startswith(path[-1]["id"] + "-"):
            bad("%s: id does not start with its parent id %s" % (nid, path[-1]["id"]))
        if not node.get("name", "").strip():
            bad("%s: empty name" % nid)
        c = node.get("center")
        if not c or not (LAT[0] <= c["latitude"] <= LAT[1] and LON[0] <= c["longitude"] <= LON[1]):
            bad("%s: center missing or outside Burundi" % nid)
        elif not burundi.contains(node, c["longitude"], c["latitude"]):
            bad("%s: center is not inside its own boundary" % nid)
        check_boundary(nid, node.get("boundary"))

    total_pop = 0
    for p in data["provinces"]:
        s = p["stats"]
        communes = p["communes"]
        zones = sum(len(c["zones"]) for c in communes)
        hills = sum(len(z["hills_neighborhoods"]) for c in communes for z in c["zones"])
        if (s["communes"], s["zones"], s["hills_neighborhoods"]) != (len(communes), zones, hills):
            bad("%s: stats do not match the lists (%s vs %s)" % (p["id"], s, (len(communes), zones, hills)))
        pop = s.get("population", {})
        if not isinstance(pop.get("value"), int) or not isinstance(pop.get("year"), int):
            bad("%s: population needs integer value and year" % p["id"])
        else:
            total_pop += pop["value"]
            commune_sum = 0
            for c in communes:
                cp = c.get("stats", {}).get("population", {})
                if not isinstance(cp.get("value"), int) or not isinstance(cp.get("year"), int):
                    bad("%s: commune population needs integer value and year" % c["id"])
                else:
                    commune_sum += cp["value"]
            if commune_sum != pop["value"]:
                bad("%s: communes add up to %d, province says %d" % (p["id"], commune_sum, pop["value"]))

    for level, expected in (("province", 5), ("commune", 42), ("zone", 451), ("colline", 3044)):
        if counts[level] != expected:
            print("note: %d %ss (the README says %d)" % (counts[level], level, expected))

    # Other data files must at least be valid JSON with the expected keys.
    water = json.load(open(os.path.join(ROOT, "water.json"), encoding="utf-8"))
    if not water.get("lakes") or not water.get("rivers"):
        bad("water.json: lakes or rivers missing")
    roads = json.load(open(os.path.join(ROOT, "roads.json"), encoding="utf-8"))
    if not roads.get("roads") or not all(r.get("ref") and r.get("path") for r in roads["roads"]):
        bad("roads.json: roads missing or incomplete")

    former_path = os.path.join(ROOT, "former-areas.json")
    if os.path.exists(former_path):
        former = json.load(open(former_path, encoding="utf-8"))
        for fc in former["former_communes"]:
            if not fc["now"]:
                bad("former-areas.json: %s has no present commune" % fc["name"])
            for n in fc["now"]:
                if n["id"] not in b.by_id:
                    bad("former-areas.json: %s points at unknown id %s" % (fc["name"], n["id"]))
                if not 0 < n["share"] <= 1:
                    bad("former-areas.json: %s has share %s" % (fc["name"], n["share"]))

    if problems:
        print("%d problem(s):" % len(problems))
        for p in problems[:50]:
            print(" -", p)
        if len(problems) > 50:
            print(" ... and %d more" % (len(problems) - 50))
        sys.exit(1)
    print("OK: %d areas, population total %s, all checks passed." % (len(b.items), format(total_pop, ",")))


if __name__ == "__main__":
    main()
