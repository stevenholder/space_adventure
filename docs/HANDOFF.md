# Handoff — 2026-12-20

Work moves from the WSL box to another PC. This file is what a new Claude Code
session needs to continue. Read it first, then `docs/ROADMAP.md` ("Phases
29–36") and the tail of `docs/QA-STATUS.md` (every phase appended its evidence
there, newest last).

## 1. Get the tree

```sh
git clone git@github.com:stevenholder/space_adventure.git
cd space_adventure
git checkout feat/phase27-combat-feel
```

Everything from this session is on that branch (not merged to main, no PR
yet). It holds: Phase 27 hands-on-weapon (T3–T6, arms passes 1–4), Phase 28
gunplay, Phase 29 item instances, Phase 30 armor/weight/cargo, Phase 31
PvP/soft death/bank, gap fixes, Phase 33 production chain, Phase 32
attachments, two playtest passes. See section 5 for exact state.

## 2. Toolchain

Easiest: the devcontainer (`.devcontainer/`, Phase 26). `x11/devcontainer.json`
for a display. It pins Go, Godot 4.7.2 mono, Blender 4.5.14 + MPFB, .NET, kind.

By hand, the versions used here:

| Tool | Version | Path used on the old box |
|---|---|---|
| Go | 1.26.6 | PATH |
| .NET SDK | 10.0 | PATH |
| Node | 22 | PATH |
| Godot (mono) | 4.7.2 | `~/opt/godot/4.7.2/Godot_v4.7.2-stable_mono_linux.x86_64` |
| Blender | 4.5.14 | `~/opt/blender/4.5.14/blender` |
| Docker | any | Postgres 17/18 containers for `make test-pg` and restart proofs |

Many commands in QA-STATUS spell those `~/opt/...` paths; keep the same layout
or set `GODOT` / `BLENDER`. Godot renders fine on software GL (Mesa llvmpipe);
no GPU needed, but in-game screenshots need a display (or xvfb).

## 3. Things git does not carry (copy the bundle)

`~/sa-handoff/` on the old box:

| File | What | Where it goes |
|---|---|---|
| `art-vendor.tar` (~1 GB) | Licensed source packs (`art/vendor/`, gitignored). Needed only to REBUILD bodies/mobs/kit from source; the built `.glb`s are in git | untar in `art/` |
| `claude-memory.tar` | Claude Code project memory (26 notes: user decisions, traps, recipes) | `~/.claude/projects/<project-dir-slug>/memory/` on the new box (slug = the repo's absolute path with `/` → `-`) |
| `references.tar` | The owner's reference photos for grips (sword, rifle, pistol, own hand on rifle, open hands) | anywhere; section 7 names them |

`art/tools/fetch_vendor.sh` can re-download most packs, but three Google Drive
packs fail on quota — use the tar.

## 4. First commands on the new box

```sh
cd server && go build ./... && go test -count=1 ./...         # ~90 s
dotnet build client/godot/SpaceAdventure.csproj               # 0 errors
$GODOT --headless --path client/godot --import                # once after clone
make godot-gate godot-test godot-codec godot-conformance
$GODOT --headless --path client/godot -- -selftest            # OVERALL: PASS
make harness            # = node test/run-all.mjs : all harness tests, fresh
                        # servers on ports 18240+, ~17 min, expect all PASS
make test-pg            # needs Docker
```

If any of these is red on a fresh clone, that is the first thing to fix —
they were green here at handoff (section 5).

## 5. State at handoff

SEE "Final state" AT THE END OF THIS FILE (filled in at the moment of the push).

## 6. Rules the owner set (standing)

- Commit or push only when the owner asks. Commits need `SA_ALLOW_COMMIT=1`.
- The main session orchestrates; implementation goes to subagents
  (`general-purpose`, model opus; mechanical work sonnet). Never `fork` for
  implementation.
- Port **18080 belongs to the owner's kind cluster** on the old box (container
  `space-adventure-control-plane`): never use it, never touch it. Harness
  scripts default to 18080 unless `SA_PORT` / `SA_SERVER_URL` are set — always
  set them, or use `make harness`, which refuses 18080. (Check whether the new
  box runs kind at all.)
- Prove persistence on Postgres via Docker, never "no Postgres".
- Kill servers by real PID; never `pkill -f` a pattern matching your own
  command line.
- Judge animation by motion numbers (`tools/fp_motion.py --anat`), grips and
  UI by eye on in-game screenshots against the reference photos. Report
  honestly, including what still looks wrong.
- A wire change has three ends: server, client, and the `.mjs` harness.
- Test on kind before any deploy. Prod deploy is CD from main.
- Owner prefers terse reports; they/them.

## 7. The two standing requests

**A. Combat look and feel** — "keep working until the fps combat is smooth and
comparable with PlanetSide 2's combat". Owner verdicts to honour:
- Sword: hammer grip, thumbs toward the blade.
- Guns held like the rifle/pistol reference sheets; pistol thumbs-forward.
- Rifle support hand: "like my hand here with the rifle in the area between
  my thumb and index finger" (own-hand photo `06ef07ee-image.jpg`): open C,
  fore-end in the thumb–index web, thumb up the left face, fingers on the
  right face, wrist straight.
- Wrists must not look twisted (limits: forearm roll ≤ 70°, flex/ext ≤ 40°,
  ulnar ≤ 30°, radial ≤ 15°).
- Arms and wrists were called "awful" before the twist bones + anatomy passes;
  the owner has not yet given a verdict on arms pass 3 or 4 sheets.

**B. Gear / crafting / economy** — "keep working on this until you have a good
playable gameplay loop. Make smart default decisions that I can review later."
All design decisions are in `docs/ROADMAP.md` "Phases 29–36" (decision table,
starting worlds, further decisions). Defaults taken by agents are marked
"defaults chosen, open to review" there and in QA-STATUS.

## 8. What is next

In order:

1. The unfinished items in "Final state" (stage-3 playthrough first: it is
   the last unproven part of the new-player arc).
2. **Owner review** of the sheets sent on 2026-12-20 (arms pass 3, support
   hand, armor/feet, gunsmith, attachments, playtest storyboards). Ask for
   their verdict before another large art pass.
3. **Phase 34 — economy and factions** (spec not written yet; write it in
   ROADMAP first with criteria from C249): player trade with escrow, markets
   at faction outposts, finite faction stock, the 3 joinable factions
   (reputation, switch cooldown/penalty), minor factions, outpost capture as
   the fight loop. No war declarations / base assault yet (owner: "use the
   current faction fighting as our gameplay loop").
4. **Phase 35 — planets**: POC world stays as starter/testing; one home planet
   per faction; one contested planet ("mini PlanetSide": one base per faction,
   many outposts/camps fought over by players and NPCs; unaligned players
   hostile to all; outposts = spawn + income + market; vehicles fight). Shard
   per planet.
5. **Phase 36 — space lanes** (shard per lane, ship combat/mining).
6. **T7 close-out of Phases 27/28**: QA-STATUS summary, GDD "First-person
   arms" rewrite, dead code removal, memory update.
7. Then PR(s) to main → kind → prod, when the owner asks. Prod upgrade path
   (old saves → item instances) was proven on Postgres 18 for player rows; an
   old chest/structure row was not tested — do that before deploying.

Known open items (not blocking): art for machines and material icons (text
fallback now); attachments hard to see in first person (grip/laser behind the
support hand); scope floats slightly above the rail; third-person two-hand
swings over wrist limits; `equipped` is `null` not `{}` for a bare character;
daily vendor caps reset on server restart (in memory).

## 9. Where things are

| Topic | Read |
|---|---|
| Design decisions, phase specs, criteria | `docs/ROADMAP.md` |
| Rules as built | `docs/GDD.md`, `docs/PROTOCOL.md`, `docs/RECIPE-TREE.md` |
| Evidence, commands, traps per phase | `docs/QA-STATUS.md` (newest at the end) |
| Harness: per-test needs, sweep runner | `test/README.md`, `test/run-all.mjs` |
| Client rig flags (scripted sessions, screenshots) | `client/godot/Game/Rig.cs`, `Boot.*.cs` (`-playtest`, `-uiShot`, `-rigHold`, `-rigBody`, `-rigWorn`, `-uiGunsmith`, …) |
| Art pipeline | `art/README.md`, `art/tools/bpy/*.py`, `art/tools/gen_weapon.py` |
| Deploy | `docs/RUNBOOK.md` |

Dev knobs (never set in kind/prod manifests): `SA_GUESTS=1`, `SA_START=item=qty,…`
(`item@G=qty` for a grade), `SA_CARRY_KG`, `SA_TIME_SCALE` (0–1, compresses
channels/respawns/machine units).

## Final state (2026-12-20, at the push)

Checks on the final merged tree, old box:

- `go build`, `go vet`, `go test -count=1 ./...`: clean. `gen_recipes.py --check`: up to date (108 recipes).
- `dotnet build`: 0 errors. `godot-gate`, `godot-test`, `godot-codec` (11), `godot-conformance` (incl. fold parity), `npm --prefix art test`, Godot `-selftest`: all PASS.
- Full harness sweep `node test/run-all.mjs`: `run-all: 41/41 PASS`.
- Postgres 18: t48/t49/t50/t51 passed there during their phases; not rerun on the very last tree. Rerun before any deploy.

Finished and merged on the branch: Phase 27 T3–T6 + arms passes 1–4, Phase 28,
29, 30, 31, gap fixes, 33, 32, integration, playtest 1, loop polish 2 (partial).

### Unfinished — loop (from "Loop polish 2" in QA-STATUS)

- **Stage 3 of the new-player path is unproven in play**: place bench + chests + smelter, link, queue, craft an armor piece from the output. Rules and guidance are in; nobody has played it through the client. (The half-played character lived in `/tmp/sa-play2/play.db` on the old box — start a fresh one.)
- Starter fight: 5 clean wins of 7 through the client; the 2 losses were driver faults (since fixed). Re-measure 5 of 5.
- Found by playing, undecided (pick defaults, record them):
  - drilling keeps landing ore past the "pinned" weight → a new player with no chest freezes; stop a gather at pinned or give an early pad chest;
  - the blob herd respawns in 20 s on top of its loot and any dropped bag;
  - hide comes only from blobs and the first crafted armor needs 6;
  - gun wear is counted per connection, so a reconnect resets it (persist it);
  - ammo cost vs the starter cull payout (about 48 of 120 CR).
- Not shot on screen: two-client overlap / revive at 1.5 m and 2.3 m; clean downed screen; storyboards from one final build.
- Stale comment in `server/internal/server/missions_test.go` `TestMissionCmdSurface`.
- `t34`/`t37` (camp bots) were made deterministic in polish 2; if either flakes under load again, look there first.

### Unfinished — look (from "Arms pass 4" in QA-STATUS)

- Colonist (`char.player`, `.f`) rifle support hand: ring + pinky curl under the belly (pinky 21–31 mm off the gun). Vanguard bodies are fine.
- Third person: two-hander READY pose left wrist radial ~40° (limit 15); one-hand sword ready pose reads hunched.
- Elbow volume when bent: not started (half-angle helper joint in `twist.py` → rebuild all bodies, armor, hair).
- Underbarrel attachments sit at/behind the support hand's index edge; either move `socket.under` ~15 mm forward or hold a fitted grip.
- First-person downed hands are hard to see under the red overlay; weapon reappears at 1/3 of the get-up.
- Hip rifle is smaller than PlanetSide 2's by spec (span 0.33); the owner may want it bigger.

### Local-only leftovers on the old box (safe to ignore)

Agent worktrees under `.claude/worktrees/`, `/tmp/sa-*` scratch, a stray test
server on :18097. Evidence sheets were copied to `~/sa-handoff/sheets/`.
