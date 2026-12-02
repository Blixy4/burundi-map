#!/usr/bin/env python3
"""Build burundi-geo.geojson, burundi-geo.csv and former-areas.json.

Run from the repository root after changing burundi-geo.json:

    python tools/build_exports.py

The outputs are derived from burundi-geo.json and carry its licence
(CC BY 3.0 IGO). former-areas.json is built from tools/former-source.json
when that file is present.
"""
import csv
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "burundi-geo.json")

LEVELS = ["province", "commune", "zone", "colline"]


def walk(data):
    """Yield (level, node, parents) for every named area, top down."""
    for p in data["provinces"]:
        yield "province", p, {}
        for c in p["communes"]:
            pc = {"province": p}
            yield "commune", c, pc
            for z in c["zones"]:
                pz = {"province": p, "commune": c}
                yield "zone", z, pz
                for h in z["hills_neighborhoods"]:
                    yield "colline", h, {"province": p, "commune": c, "zone": z}


def parent_id(level, node):
    """The id of the parent area, or an empty string for provinces."""
    parts = node["id"].split("-")
    return "-".join(parts[:-1]) if level != "province" else ""


def build_geojson(data):
    features = []
    for level, node, parents in walk(data):
        props = {
            "id": node["id"],
            "level": level,
            "name": node["name"],
            "parent_id": parent_id(level, node),
            "latitude": node["center"]["latitude"],
            "longitude": node["center"]["longitude"],
        }
        if level == "province":
            props["capital"] = node.get("capital")
            pop = node.get("stats", {}).get("population")
            if pop:
                props["population"] = pop["value"]
                props["population_year"] = pop["year"]
        features.append(
            {
                "type": "Feature",
                "properties": props,
                "geometry": {"type": "MultiPolygon", "coordinates": node["boundary"]},
            }
        )
    # Shapes that have no named entry (protected areas and similar).
    for p in data["provinces"]:
        for c in p["communes"]:
            extra = c.get("unnamed_areas")
            if not extra:
                continue
            for key, level in (("zones", "unnamed_zone_area"), ("hills_neighborhoods", "unnamed_colline_area")):
                if extra.get(key):
                    features.append(
                        {
                            "type": "Feature",
                            "properties": {
                                "id": None,
                                "level": level,
                                "name": None,
                                "parent_id": c["id"],
                            },
                            # unnamed_areas holds a list of shapes, each a MultiPolygon.
                            "geometry": {
                                "type": "MultiPolygon",
                                "coordinates": [poly for shape in extra[key] for poly in shape],
                            },
                        }
                    )
    return {
        "type": "FeatureCollection",
        "name": "burundi-geo",
        "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
        "features": features,
    }


def build_csv_rows(data):
    rows = []
    for level, node, parents in walk(data):
        pop = node.get("stats", {}).get("population") if level == "province" else None
        rows.append(
            {
                "id": node["id"],
                "level": level,
                "name": node["name"],
                "parent_id": parent_id(level, node),
                "province": parents.get("province", node if level == "province" else {}).get("name", ""),
                "commune": parents.get("commune", node if level == "commune" else {}).get("name", ""),
                "zone": parents.get("zone", node if level == "zone" else {}).get("name", ""),
                "latitude": node["center"]["latitude"],
                "longitude": node["center"]["longitude"],
                "population": pop["value"] if pop else "",
                "population_year": pop["year"] if pop else "",
            }
        )
    return rows


def build_former(data):
    """Turn the old-to-new source into a small lookup without boundaries."""
    path = os.path.join(ROOT, "tools", "former-source.json")
    if not os.path.exists(path):
        return None
    src = json.load(open(path, encoding="utf-8"))
    names = {}
    for level, node, _ in walk(data):
        names[node["id"]] = node["name"]

    communes = []
    prov_map = {}
    for fc in src["former_communes"]:
        now = [
            {"id": n["commune"], "name": names[n["commune"]], "share": n["share"]}
            for n in fc["now"]
        ]
        communes.append({"name": fc["name"], "former_province": fc["province"], "now": now})
        prov = prov_map.setdefault(fc["province"], {})
        for n in now:
            pid = n["id"].split("-")[0]
            prov[pid] = prov.get(pid, 0) + 1
    provinces = []
    for fp in src["former_provinces"]:
        ids = prov_map.get(fp["name"], {})
        provinces.append(
            {
                "name": fp["name"],
                "now": [
                    {"id": pid, "name": names[pid], "communes": count}
                    for pid, count in sorted(ids.items(), key=lambda kv: -kv[1])
                ],
            }
        )
    return {
        "source": src["source"],
        "licence": "CC BY 3.0 IGO",
        "method": src["method"],
        "note": "share is the part of the former commune that lies inside the present commune (0 to 1). In former_provinces, communes counts how many former communes touch the present province.",
        "former_provinces": provinces,
        "former_communes": communes,
    }


def main():
    data = json.load(open(SRC, encoding="utf-8"))

    gj = build_geojson(data)
    with open(os.path.join(ROOT, "burundi-geo.geojson"), "w", encoding="utf-8") as f:
        json.dump(gj, f, ensure_ascii=False, separators=(",", ":"))
    print("burundi-geo.geojson:", len(gj["features"]), "features")

    rows = build_csv_rows(data)
    with open(os.path.join(ROOT, "burundi-geo.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print("burundi-geo.csv:", len(rows), "rows")

    former = build_former(data)
    if former:
        with open(os.path.join(ROOT, "former-areas.json"), "w", encoding="utf-8") as f:
            json.dump(former, f, ensure_ascii=False, indent=1)
        print("former-areas.json:", len(former["former_communes"]), "former communes")
    else:
        print("former-areas.json: skipped (tools/former-source.json not found)", file=sys.stderr)


if __name__ == "__main__":
    main()
