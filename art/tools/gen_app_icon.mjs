// The app icon, from the site's small-size emblem (docs/visual/BRAND_GUIDE.md
// "App tile"): client/icon.ico (Windows exes, Setup, shortcuts) and
// client/godot/icon.png (game and launcher windows, the AppImage).
//   node art/tools/gen_app_icon.mjs     after changing favicon.svg; commit both files
import { readFileSync, writeFileSync } from 'node:fs';
import sharp from 'sharp';

const root = new URL('../../', import.meta.url);
const svg = readFileSync(new URL('server/internal/web/site/favicon.svg', root));
const png = (size) => sharp(svg, { density: 72 * size / 100 * 4 }).resize(size, size).ensureAlpha().png().toBuffer();

const sizes = [256, 128, 64, 48, 32, 24, 16];
const frames = await Promise.all(sizes.map(png));

// ICONDIR, one 16-byte ICONDIRENTRY per frame, then the PNG frames (0 means 256).
const head = Buffer.alloc(6 + 16 * sizes.length);
head.writeUInt16LE(1, 2);
head.writeUInt16LE(sizes.length, 4);
let offset = head.length;
sizes.forEach((size, i) => {
  const e = 6 + 16 * i;
  head[e] = head[e + 1] = size % 256;
  head.writeUInt16LE(1, e + 4);
  head.writeUInt16LE(32, e + 6);
  head.writeUInt32LE(frames[i].length, e + 8);
  head.writeUInt32LE(offset, e + 12);
  offset += frames[i].length;
});
writeFileSync(new URL('client/icon.ico', root), Buffer.concat([head, ...frames]));
writeFileSync(new URL('client/godot/icon.png', root), frames[0]);
