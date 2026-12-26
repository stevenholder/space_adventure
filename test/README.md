# test — cross-module verification

- Owner: `qa` (reports bugs, never fixes product code)

## Why parity tests, not per-side unit tests

Anything implemented twice — once in Go on the server, once in C# in the Godot
client — needs a test that runs BOTH and diffs. Per-side unit tests exercise
one implementation against itself and prove nothing about agreement, and this
project has been bitten by that twice: the strafe axis was wrong in both sims
for all of M1 (they agreed, so C5 passed and every criterion stayed green), and
the Phase 2 codecs were each internally consistent while disagreeing on framing
(one side returned bare payloads where the other expected `u16 type | payload`,
so the seq would have gone on the wire as the message type).

Hence the standing pair:

- **`t20-csharp-conformance.mjs`** (`make godot-conformance`, C40) — one input
  script through the Go sim and the C# `Sim` assembly, trajectories diffed
  per tick. `t13-collide-parity.mjs` covers the collider resolve the C5 route
  never touches.
- **`t22-csharp-codec.mjs`** (`make godot-codec`, C41) — the C# `Net` codec
  against Go-emitted vectors, byte-for-byte, both directions.

The harnesses in this directory carry their **own independent third
implementation** of the protocol and terrain, written from `docs/PROTOCOL.md`
and the GDD only — `lib/wire.mjs`, `lib/ws.mjs` (raw-TCP RFC 6455 client),
`lib/field.mjs` — so a shared bug between client and server cannot hide from
them.

## What's here

- `tNN-*.mjs` harnesses, `t2`–`t58` (t30–t33 and t39 were never written). Each runs
  alone as `node test/tNN-*.mjs` against a server (see the table below for
  what each needs) and exits non-zero on failure; `test/run-all.mjs` runs
  them all on fresh servers. The per-criterion map lives in
  `docs/QA-STATUS.md` under "Harnesses, for the C43 re-run".
- `mesh-baseline.sh` (#254) — the load baseline: seeded bots
  (`server/cmd/meshload`) against a fresh server and a throwaway Postgres per
  row, 2 to 128 clients in four traffic mixes. Needs Docker. Not a pass/fail
  test and not part of the sweep.
- Go entry points the harnesses shell out to: `server codec emit|parse`,
  `server dump`, `server collide`.
- C# entry point: `client/simdump/` (`SimDump` — `--selftest`, `--join`,
  `--predict`, `--authority`, `--collide`, `--dump`), which builds `Sim`/`Net`
  with no engine.
- The launcher (`client/launcher`, #196) has no harness: `make
  launcher-test` (its `--selftest`) covers its models, the `sa.cfg` edit and
  the exit-code table, and `--shot` its window (`test/out/ui/p196-*.png`).
  Game rigs that must go through the character select use `-uiSelectPlay`
  with a session in `sa.cfg`; every other rig (`-quitAfter`, `-uiShot`,
  `-token`) connects straight in, as before.
  For a loopback playtest that starts in the world and supports returning to
  character select, use `-localSession -play` with `SA_LOCAL_SESSION` (the
  temporary account session) and `SA_LOCAL_TOKEN` (its character) in the
  child process environment. Omit `-token`. The identity stays in memory.
  Add `-uiPanel menu -uiLeave -uiShot <path>` to exercise the menu button
  and capture the resulting roster.
- `test/out/` — committed evidence (result JSONs, reports) plus regenerable
  artifacts held back by `.gitignore`.
- The latency-injecting WS proxy used for prediction-error measurement lives in
  the harnesses (`lib/proxy.mjs`, driven by `t6`), not in the product.

## On mesh hosts

`make harness-mesh` runs the same tests with every server as a mesh host
(`SA_MESH=1`, `docs/SERVER-MESH.md`) on a Postgres database of its own; it needs
Docker, and takes `ARGS` like `make harness`. Left out: the offline tests, and
t47, which rewrites a row in the SQLite file. `ARGS=--gateway` puts a gateway and the account site in
front of each host and runs the bare tests through it, and t53, which flies from
Haven to open space and back between two hosts, t55 (the station) and t54, which
are left out without it.

## Running the sweep

One command runs every harness on fresh servers it starts itself, never on
the kind cluster's :18080:

    make harness                        # = node test/run-all.mjs
    node test/run-all.mjs t34 t43       # just those
    node test/run-all.mjs --list        # the table it runs from
    node test/run-all.mjs -j 2 --base 18240 --skip t50,t7

`test/run-all.mjs` builds `server/` into a temp dir, gives each lane a block
of 6 ports from `--base` (default 18240; 4 lanes + 1 dotnet lane =
18240–18269), and REFUSES to start if the range touches 18080 or anything
already listens in it. A **bare** test gets a server it starts
(`SA_GUESTS=1`, the test's `SA_START`, a throwaway SQLite store) and kills by
PID afterwards; a **self** test starts its own servers from the same binary
(`SA_SERVER_BIN`, `T4x_PORT`/`T50_PORT` set to the block); an **offline**
test needs no server. Every port variable is set explicitly (`SA_PORT`,
`SA_SERVER_URL`, `SA_SITE_URL`, `SA_PROXY_PORT`, `SA_TARGET_PORT`,
`T44_PORT`…`T50_PORT`). Tests that `dotnet run` client/simdump share one
build output, so they run one at a time in their own lane. It prints one
PASS/FAIL line per test (the test's summary line, its PASS/FAIL line count,
wall time), writes logs and server logs to a temp dir it names, and exits
non-zero if anything failed. A full run is about 17 min (t50 is ~15 of it).
To put Postgres under t48–t50, export `T48_DATABASE_URL`, `T49_DATABASE_URL`, `T51_DATABASE_URL`,
`T50_DATABASE_URL` (one database each) before running them. The sweep
rewrites evidence in `test/out/`; `git checkout test/out` restores it.

| test | mode | needs (the runner sets it) | typical wall time |
|---|---|---|---|
| t2 two-client | bare | std seed | 2 s |
| t3 authority | bare, dotnet | std seed; URL as argv/`SA_SERVER_URL` | 3 s |
| t4 despawn | bare | std seed | 12 s |
| t6 prediction | bare, dotnet | `SA_TARGET_PORT`, `SA_PROXY_PORT` | 21 s |
| t7 sustain | bare | std seed; `run` argument (10 clients × 60 s) | 71 s |
| t13 collide parity | offline, dotnet | — | 1 s |
| t14 buy and shoot | bare | std seed | 22 s |
| t15 persistence | bare | `SA_START=credits=1000`, a store | 3 s |
| t16 camp fight | bare | std seed | 3 min |
| t17 phase 3 QA | bare | std seed | 4 min |
| t18 authority + lag comp | bare | std seed (`weapon.pulse=1`), `SA_PROXY_PORT` | 100 s |
| t19 remote fidelity | bare | std seed | 8 s |
| t20 C# conformance | offline, dotnet | — | 4 s |
| t21 lag comp moving | bare | std seed, `SA_PROXY_PORT` | 61 s |
| t22 C# codec | offline, dotnet | — | 3 s |
| t23 drive conformance | offline, dotnet | — | 3 s |
| t24 rover | bare | std seed; drives half a kilometre to a scarp | 77 s |
| t25 flight conformance | offline, dotnet | — | 1 s |
| t26 flight | bare | std seed (`ship.v1=1`) | 63 s |
| t27 pilot latency | bare, dotnet | std seed, `SA_PROXY_PORT` | 28 s |
| t28 accounts | bare | std seed, a store; `SA_SITE_URL` defaults to the origin of `SA_SERVER_URL` | 12 s |
| t28-strict | bare, no `SA_GUESTS` | `SA_STRICT=1`, a store | 10 s |
| t29 journey | bare | std seed | 92 s |
| t34 skills loop | bare | std seed (`ship.v1`, `weapon.pulse`), a store | 2.7 min |
| t35 skill conformance | offline, dotnet | — | 4 s |
| t36 artisan | bare | std seed | 69 s |
| t37 use | bare | std seed | 68 s |
| t38 rock parity | offline, dotnet | — | 1 s |
| t40 melee | bare | std seed (`melee.sword`, `throw.frag`) | 4 s |
| t41 wildlife | bare | std seed | 73 s |
| t42 chat | bare | std seed | 7 s |
| t43 refinery | bare | NO `SA_START` (the road from nothing); cap ≥ 900 s | 6.5–10 min |
| t44 structures | self | `T44_PORT` (n, n+1), `SA_SERVER_BIN` | 4.5 min |
| t45 dock | self | `T45_PORT` (scans n..n+4) | 63 s |
| t46 gunplay | bare | std seed (`weapon.dmr`) | 99 s |
| t47 item instances | self (SQLite only) | `T47_PORT` | 38 s |
| t48 armor | self | `T48_PORT`; `T48_DATABASE_URL` = Postgres | 36 s |
| t49 PvP / soft death | self | `T49_PORT`; `T49_DATABASE_URL` = Postgres | 2.6 min |
| t50 production | self | `T50_PORT` (n..n+3); `T50_DATABASE_URL` = Postgres; sets its own `SA_TIME_SCALE=0.02`, `SA_CARRY_KG` | 14.5 min |
| t51 attachments | self | `T51_PORT` (n); `T51_DATABASE_URL` = Postgres; restarts its own server | 5 min |
| t52 one entity per token | self | `T52_PORT` (n); `T52_DATABASE_URL` = Postgres; restarts its own server twice (the last with `SA_GUESTS=1`, a guest token); asserts close 4001; waits out the 10 s silence rule once | 23 s |
| t53 crossing | two mesh hosts and a gateway (`--gateway`, or `make mesh-forward`) | std seed; `SA_PORT` = the gateway; leaves its ship at Haven | 35 s |
| t54 client crossing | as t53, and `GODOT` = the editor (left out without it), the client built | flies the real client headless, and docks it at the station; `SHOTS=<dir>` needs a display; `PART=a`, `b`, `c`: the flight, the sign-in in space, the station | 6 min |
| t56 crew | as t53 | two friends fly out and back in one party, each in their own ship, while a third member watches from Haven | 1.5 min |
| t57 same pad | as t53 | four pilots land on one pad of the station at once; no ship inside another, everyone gets out or flies off | 2 min |
| t58 theft | bare, once with `ship.v1` and once with `vehicle.rover`; `t58-haven` as t53 | a vehicle left behind stays; it is locked, and a breach kit opens it in its full time with the alarm told to its owner; taking the controls in contested space makes it the thief's; safe ground refuses both. `SA_TIME_SCALE=0.1`, else each break-in is 45 or 90 s | 50 s |
| t59 cruise | as t53; with `GODOT` the real client flies itself through 100 ms of delay and jitter | the cruise drive: Haven to a home world, to the contested world and to the sun, each in 2 to 5 minutes and slow in every zone; no start near Haven; out by key and home over the border; a broken line | 5 min |
| t60 ferry | as t53 | the scheduled shuttle: its timetable, walk in over the ramp, take a seat, the crew's seats refused, the ramp shut, up to the station on one connection with the same bag, out, back in on foot and seated by the crew, down again; it flies with nobody aboard | up to 8 min: it runs by the clock |
| t61 body build | self | `T61_PORT`; `T61_DATABASE_URL` = Postgres; restarts its own server once | 5 s |
| t62 lines | bare | the three shuttles between Haven Port and the bases on one server: timetable, pad 02, a seat, the flight, out at the base; Breakwater's rider comes back | up to 8 min: it runs by the clock |
| t64 snapshot delta | bare | two kinds of snapshot side by side: every tick shows the same world, in less than a third of the bytes | 25 s |
| t65 shown actions | bare | `SA_START` with `mat.scrap=30`: a bystander is told of a reload, a throw, a reach, work that starts and stops, and of nothing refused | 5 s |
| t66 login line | as t53, with limits of its own (`limits` in the runner's table); with `GODOT` the real client is one of them | a game for three with more who want in: positions, a connection taken over, a turn, the idle one sent away, a higher limit | 1.5 min |
| t67 arrival line | as t53, with limits of its own; with `GODOT` the real client is the first in line, `SHOTS=<dir>` needs a display | space takes one ship and two more want in: they hover and keep their places, a turn and its minute, the crossing, the second moves up | 1.5 min |
| t68 moves | bare | crouch, slide, roll and climb as another player sees them: speeds, ticks, the row's flags, no shot in a roll, a shot over a crouched player that hits a standing one, and a barrel climbed and stood on | 45 s |
| t70 factions | self | `SA_PORT`; `T70_DATABASE_URL` = Postgres. The frontier's planet with a zone of its own: a recruiter's refusals, joining, `worn` and `standing`, a guard that shoots at a member and not at a guest, a guest who shoots first, guards against a raider, a restart, leaving | 1 min |
| t72 frontier war | self | `SA_PORT`; `T72_DATABASE_URL` = Postgres. The frontier without its buildings and with a crossing 300 m from the start: the `war` message, freight at a counter, the faction's store, taking the crossing, a truck that drives there round a guest who stands in its way, coming back there after death, a restart | 5 min |
| t73 first evening | self | `SA_PORT`; `SA_EVENING` = a file of ways to use again. The whole shipped frontier, but for the raiders of X1: joining the Compact, a truck drawn and loaded at the counter, 5 km driven to Marrow Bridge, the bridge taken, the cases sold, a death, coming back there, and the drive home. Go writes the ways first, from the server's own roads (`TestEveningWays`) | 21 min |
| t69 frontier ground | offline, dotnet | seven walks over the contested frontier's ground (a river, a wood, a mountain, a lake, a town, a road, a cube edge) through the Go sim and the C# sim: the same to 1e-10 m, each over 15 m long; and ten in its water: in at a run, a swim and out again, wading, a bay, moves, a fall, a rover and a truck at the shore, a rover and a ship that fell in | 25 s |
| t74 freight between the worlds | self | `SA_PORT`; `T74_DATABASE_URL` = Postgres. The frontier without its buildings; sets its own `SA_FREIGHT=demo`, `SA_TIME_SCALE=0.02` | 1.5 min |
| t75 first cells | self (SQLite only) | `SA_PORT`. A new account's character with the station's pistol and 24 cells and nothing given makes 60 cells at Hearthfall: sulfur and carbon by hand, three animals, the public forge; metres and seconds of each part in `test/out/t75-first-cells.json`. A guest beside it gets no weapon there | 2.7 min |
| t71 hangar | bare, + rover | a stored ship asked for at a kiosk, refused to a stranger and at a distance, down and up by a lift that three clients see the same, its box in the way, its hold whole after its owner was away, put away from the seat, and a line of seven for four pads | 90 s |
| t55 station | as t53 | two pilots dock, walk and see each other; one line breaks; one flies home | 2.5 min |

Every server is on Haven, the default world, except where the runner's table
says `world: TEST`: those tests need what Haven does not have (raiders, contested
ground, wildlife, every kind of node by the pad) and run on the test world,
[`world/`](world/README.md). To run one of them by hand, start its server from
`server/` with `SA_WORLD=../test/world`; kind serves Haven. `--world haven` or
`--world test` puts every test on one world. `lib/world.mjs` has the test world's
ground, zones and herds, `campRoute` (the walk from spawn into the raider camp)
and `way`, which gives the steps between any two of its sites.

"std seed" is `SA_GUESTS=1 SA_START="credits=3000,ammo.cell=120,ship.v1=1,weapon.pulse=1,weapon.dmr=1,melee.sword=1,throw.frag=2"`,
the same as kind's `deploy/manifests/10-server.yaml`.

## The bare-server seed (Phase 33)

A new character starts with nothing, and since Phase 33 the quartermaster
sells only starter gear (sidearm, Scout armor, drill, cutter, cells,
medkits, grade-1 raws/refined on a daily cap). A harness that needs
anything else gets it from the server's `SA_START` seed, granted when the
character is created:

- the standard recipe (kind's `deploy/manifests/10-server.yaml` carries it):
  `SA_GUESTS=1 SA_START="credits=3000,ammo.cell=120,ship.v1=1,weapon.pulse=1,weapon.dmr=1,melee.sword=1,throw.frag=2"`
  — t15 wants `credits=1000` instead (its fresh-token check); the DMR is
  t46's, the cutlass and frags t40's;
- t43 wants NO `SA_START` at all (the road from nothing);
- On kind, what guests of a run leave standing stays there now: vehicles outlive
  the server. When the pads fill up, scale the server to 0 and delete the rows of
  your runs from `vehicle`.
- t44, t45, t47, t48, t49, t50 start their own servers with their own seeds
  (t50: `T50_PORT` pins n..n+3, `T50_DATABASE_URL` runs it on Postgres).

Ports for a bare run: `SA_PORT` / `SA_SERVER_URL` pick the server (t6:
`SA_TARGET_PORT`);
`SA_PROXY_PORT` moves the latency proxy of t6, t18, t21 and t27; `T44_PORT`,
`T45_PORT`, `T47_PORT`, `T48_PORT`, `T49_PORT`, `T52_PORT` pin the self-starting ones.
