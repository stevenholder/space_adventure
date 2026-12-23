# Working on Space Adventure — rules for every agent

This file is for any coding agent (Claude Code, Codex, Antigravity, others) and
any human. It is the shared source of truth for how work is done here. Tool
memories and private notes do not count: if a rule matters, it is written in
this repo.

## Read first

| What | Where |
|---|---|
| Phase plan, decisions, criteria, what is next | `docs/ROADMAP.md` |
| Visual direction, brand, world, factions, UI standards, VIS roadmap | `docs/visual/` (start at `ART_BIBLE.md`; work order in `ART_ROADMAP.md`) |
| Rules as built | `docs/GDD.md`, `docs/PROTOCOL.md`, `docs/RECIPE-TREE.md` |
| Evidence per phase, commands, traps (newest at the end) | `docs/QA-STATUS.md` |
| Current state and open items | `docs/HANDOFF.md` |
| Harness: per-test needs, sweep runner | `test/README.md`, `test/run-all.mjs` |
| Art pipeline | `art/README.md` |
| Deploy | `docs/RUNBOOK.md` |

## Roles

- **Owner:** decides scope, approves merges to `main` and every production deploy.
- **Gameplay track** (`docs/ROADMAP.md`, phases): server, client, harness, data.
- **Visual production track** (`docs/visual/ART_ROADMAP.md`, milestones
  `VIS-01`, `VIS-02`, …): art direction, brand, worldbuilding, UI/UX and
  asset specifications. ChatGPT leads this track and is the default
  independent reviewer. The documents in `docs/visual/` are the approved
  visual baseline; gameplay rules, numbers and the wire stay with
  `docs/GDD.md`, `docs/ROADMAP.md` and `docs/PROTOCOL.md`. GitHub issues
  titled `ART-01`… are individual art fixes inside that track.
- `.omp/AGENTS.md` (module ownership by path) still applies where it does
  not conflict with this file; this file wins.

## How work flows

- **Every agent reads this file and the current `docs/ROADMAP.md` (and
  `docs/visual/` for visual or UI work) before starting.**
- **GitHub issues are the shared work queue.** Each issue has exactly one
  implementation owner: take it by assigning yourself or commenting, and do
  not start work another agent owns.
- **One issue = one independent task branch = one pull request into `main`.**
  Branch from an up-to-date `main`. Keep branches short-lived; a finished
  phase is merged, not parked, so every agent works from the same roadmap,
  docs and code. Two agents never work in the same checkout: use your own
  clone or a git worktree.
- **Shared contracts are documented before parallel work starts.** A wire
  message, a store schema, a data file format, or an asset interface that
  more than one task depends on is written down first (`docs/PROTOCOL.md`,
  `docs/GDD.md`, the phase spec, or the VIS brief) in its own small PR, and
  the parallel tasks build to that text.
- **The pull request carries the docs.** A change to rules updates `docs/GDD.md`;
  a wire change updates `docs/PROTOCOL.md`; a finished task appends its
  evidence (commands and results) to the end of `docs/QA-STATUS.md`; a design
  default you chose goes in `docs/ROADMAP.md` marked "defaults chosen, open to
  review". Found something you will not fix now? Open an issue.
- **Independent review before merge.** Every PR is reviewed by an agent or
  person who did not write it. The author does not merge their own
  unreviewed work.
- **Merging to `main` deploys nothing.** A production release is a manual
  dispatch of `deploy.yml` from `main` that names a successful `main` CI run
  and its exact commit, approved twice in the `production` environment
  (`docs/RUNBOOK.md` "Deploy and release"). No merge and no release without
  the owner's approval. Before a merge that changes the server: prove it on
  kind (`make up`, then the harness against it) and, if stored data changes
  shape, prove the migration from a database written by current `main` on
  Postgres. Rehearse a release with `target=rehearsal` before the real one.
  Do not change deployments by hand while a release is running (#159).
  Changes under `docs/**` and `*.md` only skip CI, so a docs-only commit is
  never a release candidate.
- Commit or push only when the owner asks. Commits need `SA_ALLOW_COMMIT=1`
  (a hook blocks them otherwise).

## Replacing or adding assets

- **Existing gameplay contracts are preserved.** A replacement asset keeps
  the ids, node names, clip names, scale, origin and facing the game reads.
  `npm --prefix art test` and the client `-selftest` check many of them.
- **Skeletons, sockets, colliders and shared interfaces are coordinated
  before implementation.** A change to a rig's bones, a socket's name or
  position, a collider, a hitbox, an item or structure id, or anything the
  server sim or the wire depends on needs an issue that names the change and
  agreement from the gameplay owner of that system first. Colliders and
  sockets are gameplay data: the server and the conformance tests depend on
  them.

## Rules that have cost time before

- **A wire change has three ends:** the Go server, the Godot client, and the
  `.mjs` harness. Change all three, then run `make godot-codec`.
- **Port 18080 belongs to the kind cluster.** Never bind it for a test server.
  Harness scripts default to it unless `SA_PORT` / `SA_SERVER_URL` are set, so
  always set them, or use `make harness` (fresh servers on 18240+).
- Kill servers by real PID. Never `pkill -f` a pattern.
- Prove persistence on Postgres through Docker (`make test-pg`), not only SQLite.
- Harness runs rewrite tracked files in `test/out/`: `git checkout test/out`
  afterwards unless the change is intended.
- Judge UI and grips by eye on in-game screenshots; judge animation by the
  motion numbers (`tools/fp_motion.py --anat`). Report honestly, including what
  still looks wrong and what was not verified.
- Dev knobs (`SA_GUESTS`, `SA_START`, `SA_CARRY_KG`, `SA_TIME_SCALE`) never go
  into kind or production manifests.

## The sweep (green before you say it works)

```sh
(cd server && gofmt -l . && go build ./... && go vet ./... && go test -count=1 ./...)
dotnet build client/godot/SpaceAdventure.csproj
make godot-gate godot-test godot-codec godot-conformance launcher-test
$GODOT --headless --path client/godot -- -selftest     # OVERALL: PASS
npm --prefix art test
make harness                                            # all harness tests, ~17 min
make test-pg                                            # needs Docker
```

Toolchain versions and setup: `docs/HANDOFF.md` section 2, or the devcontainer.
