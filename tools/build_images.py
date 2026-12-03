#!/usr/bin/env python3
"""Rebuild the pictures in docs/images/ from the data and from real command output.

    python tools/build_images.py

Writes SVG files (GitHub shows them in the README):
  map-provinces.svg    the 5 provinces
  map-communes.svg     the 42 communes shaded by 2024 population
  cli-locate.svg, cli-tree.svg, cli-near.svg, cli-stats.svg
      the output of real burundi-m commands

Needs only Python 3.8 or later. Run it again after the data or the output
format of burundi-m changes, and commit the result.
"""
import contextlib
import io
import math
import os
import sys
from xml.sax.saxutils import escape

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
import burundi  # noqa: E402

OUT = os.path.join(ROOT, "docs", "images")

# ----------------------------------------------------------------------
# Terminal pictures
# ----------------------------------------------------------------------

CHAR_W = 8.4
LINE_H = 20


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = burundi.main(list(argv))
    assert code == 0, argv
    return out.getvalue().rstrip("\n").split("\n")


def terminal_svg(command, lines):
    """A dark terminal window showing one command and its output."""
    shown = ["$ " + command] + lines
    width = int(max(len(l) for l in shown) * CHAR_W) + 48
    width = max(width, 420)
    height = 44 + len(shown) * LINE_H + 22
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" role="img">' % (width, height, width, height),
        "<title>burundi-m %s</title>" % escape(command.replace("burundi-m ", "", 1)),
        '<rect width="%d" height="%d" rx="10" fill="#1e2420"/>' % (width, height),
        '<rect width="%d" height="30" rx="10" fill="#2a322d"/>' % width,
        '<rect y="20" width="%d" height="10" fill="#2a322d"/>' % width,
        '<circle cx="18" cy="15" r="5" fill="#e0614f"/>',
        '<circle cx="36" cy="15" r="5" fill="#e3b341"/>',
        '<circle cx="54" cy="15" r="5" fill="#57ab5a"/>',
        '<g font-family="Consolas, Menlo, \'DejaVu Sans Mono\', monospace" font-size="14" xml:space="preserve">',
    ]
    y = 56
    parts.append('<text x="24" y="%d" fill="#7ee0a0">$</text>' % y)
    parts.append('<text x="%.1f" y="%d" fill="#f2f5f3">%s</text>' % (24 + 2 * CHAR_W, y, escape(command)))
    for line in lines:
        y += LINE_H
        fill = "#c9d4ce"
        stripped = line.strip()
        if stripped and stripped.split()[0] in ("ID", "KM", "LEVEL", "PROVINCE") and "  " in stripped:
            fill = "#8fb8a0"
        parts.append('<text x="24" y="%d" fill="%s">%s</text>' % (y, fill, escape(line)))
    parts.append("</g></svg>")
    return "\n".join(parts) + "\n"


# ----------------------------------------------------------------------
# Maps
# ----------------------------------------------------------------------


def simplify(points, tolerance):
    """Douglas-Peucker. points is a list of (x, y). A closed ring is split in
    two at the point farthest from its start, because the line from a point to
    itself has no direction."""
    if len(points) < 4:
        return points
    if points[0] == points[-1]:
        x0, y0 = points[0]
        mid = max(range(len(points)), key=lambda i: (points[i][0] - x0) ** 2 + (points[i][1] - y0) ** 2)
        if mid in (0, len(points) - 1):
            return points
        return simplify(points[: mid + 1], tolerance)[:-1] + simplify(points[mid:], tolerance)
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        a, b = stack.pop()
        ax, ay = points[a]
        bx, by = points[b]
        dx, dy = bx - ax, by - ay
        norm = math.hypot(dx, dy) or 1e-12
        far, far_i = 0.0, None
        for i in range(a + 1, b):
            px, py = points[i]
            d = abs(dy * (px - ax) - dx * (py - ay)) / norm
            if d > far:
                far, far_i = d, i
        if far_i is not None and far > tolerance:
            keep[far_i] = True
            stack.append((a, far_i))
            stack.append((far_i, b))
    return [p for p, k in zip(points, keep) if k]


class Projection:
    """Equirectangular, with longitudes squeezed by cos(latitude)."""

    def __init__(self, nodes, width, margin):
        xs, ys = [], []
        for node in nodes:
            for polygon in node["boundary"]:
                for x, y in polygon[0]:
                    xs.append(x)
                    ys.append(y)
        self.k = math.cos(math.radians(sum(ys) / len(ys)))
        self.x0, self.x1 = min(xs), max(xs)
        self.y0, self.y1 = min(ys), max(ys)
        self.scale = (width - 2 * margin) / ((self.x1 - self.x0) * self.k)
        self.margin = margin
        self.width = width
        self.height = int((self.y1 - self.y0) * self.scale + 2 * margin)

    def xy(self, lon, lat):
        return (
            self.margin + (lon - self.x0) * self.k * self.scale,
            self.margin + (self.y1 - lat) * self.scale,
        )


def path_for(node, proj, tolerance=0.004):
    d = []
    for polygon in node["boundary"]:
        for ring in polygon:
            pts = simplify([(x, y) for x, y in ring], tolerance)
            if len(pts) < 3:
                continue
            coords = [proj.xy(x, y) for x, y in pts]
            d.append("M" + "L".join("%.1f %.1f" % c for c in coords) + "Z")
    return "".join(d)


PROVINCE_FILL = {"BH": "#9fd2b0", "BJ": "#f2b8a0", "BR": "#a9c4ea", "BT": "#e8d28a", "GT": "#c9b3e0"}
POP_STEPS = ["#e6f1e0", "#bfe0b8", "#8cc79a", "#55a77f", "#2c7c64", "#17503f"]
POP_BREAKS = [150000, 250000, 350000, 450000, 600000]
INK = "#2b2f2d"


def shade(value):
    for i, limit in enumerate(POP_BREAKS):
        if value < limit:
            return POP_STEPS[i]
    return POP_STEPS[-1]


def label(x, y, text, size=13, weight="500", color=INK, halo=True):
    stroke = ' stroke="#ffffff" stroke-width="3" stroke-opacity="0.85" paint-order="stroke"' if halo else ""
    return ('<text x="%.1f" y="%.1f" text-anchor="middle" font-size="%d" font-weight="%s" fill="%s"%s>%s</text>'
            % (x, y, size, weight, color, stroke, escape(text)))


def map_provinces(data):
    provinces = data["provinces"]
    proj = Projection(provinces, 640, 20)
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" role="img">'
             % (proj.width, proj.height, proj.width, proj.height),
             "<title>Burundi's 5 provinces</title>",
             '<rect width="100%" height="100%" fill="#ffffff"/>',
             '<g font-family="Segoe UI, Helvetica, Arial, sans-serif">']
    for p in provinces:
        parts.append('<path d="%s" fill="%s" stroke="#ffffff" stroke-width="2" stroke-linejoin="round"/>'
                     % (path_for(p, proj), PROVINCE_FILL[p["id"]]))
    for p in provinces:
        x, y = proj.xy(p["center"]["longitude"], p["center"]["latitude"])
        parts.append(label(x, y, p["name"], 15, "600", halo=False))
        pop = p["stats"]["population"]["value"]
        parts.append(label(x, y + 17, "{:,}".format(pop), 12, "400", "#44504a", halo=False))
    parts.append(label(proj.width / 2, proj.height - 6, "Burundi: 5 provinces, 42 communes, 2024 census", 12, "400", "#5b6b64", halo=False))
    parts.append("</g></svg>")
    return "\n".join(parts) + "\n"


def map_communes(data):
    provinces = data["provinces"]
    communes = [c for p in provinces for c in p["communes"]]
    proj = Projection(provinces, 640, 20)
    extra = 120
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" role="img">'
             % (proj.width, proj.height + extra, proj.width, proj.height + extra),
             "<title>Burundi's communes shaded by 2024 census population</title>",
             '<rect width="100%" height="100%" fill="#ffffff"/>',
             '<g font-family="Segoe UI, Helvetica, Arial, sans-serif">']
    for c in communes:
        v = c["stats"]["population"]["value"]
        parts.append('<path d="%s" fill="%s" stroke="#ffffff" stroke-width="1" stroke-linejoin="round"/>'
                     % (path_for(c, proj), shade(v)))
    for p in provinces:
        parts.append('<path d="%s" fill="none" stroke="#33413a" stroke-width="1.6" stroke-linejoin="round"/>'
                     % path_for(p, proj))
    top = sorted(communes, key=lambda c: -c["stats"]["population"]["value"])[:5]
    for c in top:
        x, y = proj.xy(c["center"]["longitude"], c["center"]["latitude"])
        parts.append('<text x="%.1f" y="%.1f" text-anchor="middle" font-size="12" font-weight="600" fill="#ffffff" stroke="#10241b" stroke-width="3" stroke-opacity="0.7" paint-order="stroke">%s</text>' % (x, y + 4, escape(c["name"])))
    # Legend
    names = ["under 150,000", "150,000 to 250,000", "250,000 to 350,000", "350,000 to 450,000", "450,000 to 600,000", "600,000 and over"]
    ly = proj.height + 8
    parts.append(label(24, ly + 10, "Population by commune, 2024 census", 13, "600", halo=False).replace('text-anchor="middle"', 'text-anchor="start"'))
    for i, (col, name) in enumerate(zip(POP_STEPS, names)):
        cx = 24 + (i % 3) * 200
        cy = ly + 26 + (i // 3) * 22
        parts.append('<rect x="%d" y="%d" width="16" height="14" fill="%s" stroke="#33413a" stroke-width="0.5"/>' % (cx, cy, col))
        parts.append('<text x="%d" y="%d" font-size="12" fill="%s">%s</text>' % (cx + 24, cy + 11, INK, name))
    parts.append('<text x="24" y="%d" font-size="11" fill="#5b6b64">Preliminary results. Source: ISTEEBU (RGPHAE 2024).</text>' % (proj.height + extra - 12))
    parts.append("</g></svg>")
    return "\n".join(parts) + "\n"


def main():
    os.makedirs(OUT, exist_ok=True)
    data = burundi.load().data
    files = {
        "map-provinces.svg": map_provinces(data),
        "map-communes.svg": map_communes(data),
        "cli-locate.svg": terminal_svg("burundi-m locate -c Nyanza -f", run("locate", "-c", "Nyanza", "-f")),
        "cli-tree.svg": terminal_svg("burundi-m locate -z Mukungu --in BR-C05 -t",
                                     run("locate", "-z", "Mukungu", "--in", "BR-C05", "-t")),
        "cli-near.svg": terminal_svg("burundi-m near -3.3822 29.3644 -n 3", run("near", "-3.3822", "29.3644", "-n", "3")),
        "cli-stats.svg": terminal_svg("burundi-m stats", run("stats")),
    }
    for name, svg in files.items():
        with open(os.path.join(OUT, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(svg)
        print("%s: %d bytes" % (name, len(svg.encode("utf-8"))))


if __name__ == "__main__":
    main()
