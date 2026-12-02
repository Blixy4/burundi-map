// Burundi administrative areas for JavaScript (Node 18+ and browsers).
//
//   import { load } from "./burundi.mjs";
//   const b = await load();
//   console.log(b.locate(-3.3822, 29.3644).map(a => a.name));
//
// Command line (Node 18+):
//   node burundi.mjs locate -3.3822 29.3644
//   node burundi.mjs search Bisinde
//
// Licence: CC BY 3.0 IGO, like the data. Credit: Blixy4, IGEBU, OCHA (HDX).

export const REPO = "https://raw.githubusercontent.com/Blixy4/burundi-map/main/";
export const LEVELS = ["province", "commune", "zone", "colline"];
const CHILD_KEY = { province: "communes", commune: "zones", zone: "hills_neighborhoods" };

/** Lower case, no accents, no punctuation. */
export function norm(text) {
  return String(text)
    .normalize("NFKD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]/g, "");
}

function ringContains(ring, lon, lat) {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i];
    const [xj, yj] = ring[j];
    if (yi > lat !== yj > lat && lon < ((xj - xi) * (lat - yi)) / (yj - yi) + xi) {
      inside = !inside;
    }
  }
  return inside;
}

function bboxOf(boundary) {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const polygon of boundary) {
    for (const [x, y] of polygon[0]) {
      if (x < x0) x0 = x;
      if (x > x1) x1 = x;
      if (y < y0) y0 = y;
      if (y > y1) y1 = y;
    }
  }
  return [x0, y0, x1, y1];
}

const boxes = new WeakMap();

/** True if the point lies inside the node's boundary (holes respected). */
export function contains(node, lon, lat) {
  let box = boxes.get(node);
  if (!box) boxes.set(node, (box = bboxOf(node.boundary)));
  if (lon < box[0] || lon > box[2] || lat < box[1] || lat > box[3]) return false;
  return node.boundary.some(
    (polygon) =>
      ringContains(polygon[0], lon, lat) &&
      !polygon.slice(1).some((hole) => ringContains(hole, lon, lat))
  );
}

export class Burundi {
  constructor(data) {
    this.data = data;
    this.items = []; // { level, node, path }
    for (const p of data.provinces) this.#add("province", p, []);
    this.byId = new Map(this.items.map((it) => [it.node.id, it]));
  }

  #add(level, node, path) {
    this.items.push({ level, node, path });
    const key = CHILD_KEY[level];
    if (!key) return;
    const next = LEVELS[LEVELS.indexOf(level) + 1];
    for (const child of node[key] || []) this.#add(next, child, [...path, node]);
  }

  get provinces() {
    return this.data.provinces;
  }

  /** Areas whose id equals text, or whose name matches it. */
  find(text, level = null) {
    const t = String(text).trim();
    const byId = this.byId.get(t.toUpperCase());
    if (byId) return !level || byId.level === level ? [byId] : [];
    const key = norm(t);
    return this.items.filter((it) => norm(it.node.name) === key && (!level || it.level === level));
  }

  /** Areas whose name contains text. */
  search(text) {
    const key = norm(text);
    return key ? this.items.filter((it) => norm(it.node.name).includes(key)) : [];
  }

  /**
   * Children of an area (id or name). When several areas share a name, the
   * highest level wins (a province before a commune). Use the id to be exact.
   */
  children(text) {
    const hit = this.find(text).sort((a, b) => LEVELS.indexOf(a.level) - LEVELS.indexOf(b.level))[0];
    return hit ? hit.node[CHILD_KEY[hit.level]] || [] : [];
  }

  /**
   * The areas that hold a point, from province down to the deepest match.
   * An empty array means the point is outside Burundi.
   */
  locate(lat, lon) {
    const chain = [];
    let nodes = this.data.provinces;
    for (const level of LEVELS) {
      const hit = nodes.find((n) => contains(n, lon, lat));
      if (!hit) break;
      chain.push(hit);
      nodes = hit[CHILD_KEY[level]] || [];
    }
    return chain;
  }
}

/** Load burundi-geo.json from a URL, a file path (Node), or an object. */
export async function load(source = REPO + "burundi-geo.json") {
  if (typeof source === "object") return new Burundi(source);
  if (/^https?:\/\//.test(source)) {
    const res = await fetch(source);
    if (!res.ok) throw new Error(`Could not load ${source}: ${res.status}`);
    return new Burundi(await res.json());
  }
  const { readFile } = await import("node:fs/promises");
  return new Burundi(JSON.parse(await readFile(source, "utf8")));
}

// Small command line, only when this file itself is run with Node.
const isMain = typeof process !== "undefined" && /burundi\.mjs$/.test(process.argv?.[1] ?? "");

if (isMain) {
  const [cmd, ...rest] = process.argv.slice(2);
  const local = new URL("./burundi-geo.json", import.meta.url);
  const { existsSync } = await import("node:fs");
  const { fileURLToPath } = await import("node:url");
  const path = existsSync(fileURLToPath(local)) ? fileURLToPath(local) : REPO + "burundi-geo.json";
  const b = await load(path);
  if (cmd === "locate") {
    const chain = b.locate(parseFloat(rest[0]), parseFloat(rest[1]));
    if (!chain.length) {
      console.error("Outside Burundi.");
      process.exit(1);
    }
    chain.forEach((n, i) => console.log(LEVELS[i].padEnd(10), n.id.padEnd(16), n.name));
  } else if (cmd === "search") {
    for (const { level, node, path: p } of b.search(rest.join(" "))) {
      console.log(level.padEnd(10), node.id.padEnd(16), [...p, node].map((x) => x.name).join(" > "));
    }
  } else if (cmd === "provinces") {
    b.provinces.forEach((p) => console.log(p.id.padEnd(4), p.name.padEnd(12), p.stats.population.value));
  } else {
    console.log("Usage: node burundi.mjs provinces | search <text> | locate <lat> <lon>");
  }
}
