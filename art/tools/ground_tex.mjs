/**
 * The ground of the contested frontier (client Game/LandPaint.cs): tiling photo
 * textures of ambientCG (CC0), two sheets each in art/tex:
 *   ground_<name>.webp    its colour
 *   ground_<name>_d.webp  red and green the normal's x and y (OpenGL), blue its height
 * Usage: node tools/ground_tex.mjs [name ...]   (needs sharp and unzip; fetches from ambientcg.com)
 */
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import sharp from "sharp";

const art = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const vendor = path.join(art, "vendor", "ambientcg"); // not in git
export const SHEETS = {
  steppe: "Grass004", moss: "Ground037", litter: "Ground048", sand: "Ground080", red: "Ground067",
  rock: "Rock051", cliff: "Rock030", gravel: "Gravel023", snow: "Snow006", asphalt: "Asphalt025C",
};
const only = process.argv.slice(2);
const manifestFile = path.join(art, "manifest.json");
const rows = [];
await Promise.all(Object.entries(SHEETS).filter(([n]) => !only.length || only.includes(n)).map(async ([name, id]) => {
  const dir = path.join(vendor, id);
  if (!existsSync(dir)) {
    mkdirSync(dir, { recursive: true });
    const zip = path.join(dir, "a.zip");
    const res = await fetch(`https://ambientcg.com/get?file=${id}_1K-JPG.zip`);
    if (!res.ok) throw new Error(`${id}: ${res.status}`);
    writeFileSync(zip, Buffer.from(await res.arrayBuffer()));
    execFileSync("unzip", ["-qo", zip, "-d", dir]);
  }
  const f = (what) => path.join(dir, `${id}_1K-JPG_${what}.jpg`);
  const size = 1024;
  await sharp(f("Color")).resize(size, size).webp({ quality: 82 }).toFile(path.join(art, "tex", `ground_${name}.webp`));
  const [n, h] = await Promise.all([
    sharp(f("NormalGL")).resize(size, size).removeAlpha().raw().toBuffer(),
    sharp(f("Displacement")).resize(size, size).greyscale().normalise().raw().toBuffer(),
  ]);
  const out = Buffer.alloc(size * size * 3);
  for (let i = 0; i < size * size; i++) {
    out[3 * i] = n[3 * i];
    out[3 * i + 1] = n[3 * i + 1];
    out[3 * i + 2] = h[i];
  }
  await sharp(out, { raw: { width: size, height: size, channels: 3 } }).webp({ quality: 84 }).toFile(path.join(art, "tex", `ground_${name}_d.webp`));
  for (const [tail, what] of [["", "colour"], ["_d", "normal and height"]])
    rows.push({ id: `tex.ground.${name}${tail && ".d"}`, file: `tex/ground_${name}${tail}.webp`, tris: 0, license: "CC0",
      source: "tools/ground_tex.mjs", description: `Ground of the contested frontier, ${name}: ${what}`, source_url: `https://ambientcg.com/a/${id}`, author: "ambientCG" });
}));
const m = JSON.parse(readFileSync(manifestFile));
const ids = new Set(rows.map((r) => r.id));
m.assets = [...m.assets.filter((a) => !ids.has(a.id)), ...rows.sort((a, b) => (a.id < b.id ? -1 : 1))];
writeFileSync(manifestFile, JSON.stringify(m, null, 2) + "\n");
console.log(rows.length, "sheets");
