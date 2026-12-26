/**
 * The true ground of a place, as the server's generator makes it from the site files there are now:
 * <out>.h land and <out>.w water, metres over the node, 401 x 401 float32, every 2 m from 400 m west
 * and south of it. For town.mjs (--ground=<out>.h) and tools/bpy/frontier_site.py.
 * Also <out>.far (land and water every 4 m to 1200 m) and <out>.json (ways, bridges and plants round it),
 * for the pictures of tools/bpy/frontier_view.py.
 *
 * node art/tools/sites/heights.mjs C0 <out>
 */
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url)), server = path.resolve(here, "../../../server"), [id, out] = process.argv.slice(2);
if (!out) { console.error("usage: heights.mjs <site> <out>"); process.exit(1); }
const dir = fs.mkdtempSync(path.join(os.tmpdir(), "sa-heights-")), overlay = path.join(dir, "overlay.json");
fs.writeFileSync(overlay, JSON.stringify({ Replace: { [path.join(server, "internal/frontier/zz_heights_test.go")]: path.join(here, "heights.go.txt") } }));
const run = spawnSync("go", ["test", "-count=1", "-overlay", overlay, "-run", "^TestHeights$", "./internal/frontier"], { cwd: server, stdio: "inherit", env: { ...process.env, SA_SITE: id, SA_HEIGHTS: path.resolve(out) } });
fs.rmSync(dir, { recursive: true });
process.exit(run.status ?? 1);
