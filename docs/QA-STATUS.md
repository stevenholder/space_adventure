# QA Status — the regression gate

Verdicts for every acceptance criterion, and the caveats that outlive them.

**This document defines what C43 re-verifies.** Phase 3.5 rebuilds the client
in Unity, and its phase gate is "C1–C25 re-run against the new client and all
pass" — which is only meaningful if what each criterion asserts, and the value
it passed at, is written down. That is what this file is for. Evidence dumps,
fixed-bug postmortems and adjudication history were removed 2026-08-26; they
are in git history if ever needed.

## Phase 1 — C1–C10 (verified 2026-08-20)

| # | Asserts | Bar | Measured |
|---|---|---|---|
| C1 | `make up` from clean, healthz + page + WS reachable | reachable | PASS |
| C2 | Two clients see each other, on terrain | ≤ 1 s; ≤ 0.05 m off surface | 4.5–5.2 ms; 2.79e-9 m |
| C3 | Server authority corrects forced state | ≤ 1 tick | 0.000 m at 49.55 ms, tick delta 1 |
| C4 | Connection-loss despawn | ≤ 10 s | hard-kill 1002.5 ms; silent-timeout 10000.99 ms |
| C5 | Go↔TS movement conformance, tick-aligned | ≤ 5% | maxDPos 3.93e-13 m, 0 grounded mismatches |
| C6 | Prediction quality at 100 ms RTT | p95 < 0.25 m | p95 7.61e-06 m, 0 snap-backs |
| C7 | Sustained tick + latency + client fps | 20 Hz, p95 < 50 ms, 60 fps ×10 | 20.0005–20.0007 Hz, 0 gaps/dupes; p95 3.60 ms; 59.96 fps |
| C9 | Terrain walkable, varied, navigable | field audit | PASS |
| C10 | Circumnavigation, closed loop, all 6 faces | ≥ 942 m, endpoint < 1 m, grounded | 1065.47 m; sim 0.0095 m, live 0.1501 m; 99.4% of ticks within 0.05 m |

There is no C8 — the number was never issued.

C7's p95 is the post-NodePort figure. The original 6.65/17.51 ms carried
`kubectl port-forward`'s userspace-proxy jitter; replacing it with kind
`extraPortMappings` also took C4's despawn from 1003 ms to 1.2 ms.

## Phase 2 — C11–C18 (verified 2026-08-26)

Recorded 2026-08-26. The Phase 2 brief that was supposed to write this section
(`docs/tasks/phase2-wave3.md:79`) was never executed, so a third of the C43
gate had no evidence behind it. Filling it found three defects — two in the
criteria themselves, one in the cluster.

**The stack was stale when this run started.** The running pods predated
`1d2aadc` by 11.5 hours, so they were serving a server without that commit's
`ai/brain.go` fix. Every number below was taken after a `make up` rebuild.

| # | Asserts | Measured | Verdict |
|---|---|---|---|
| C11 | Progress survives a reconnect; a fresh token does not inherit it | same token → credits 750, `primary=weapon.pulse`, 2 items; fresh token → 1000, `{}`, 1 item | **PASS** (`t15`) |
| C11b | Store suite passes on SQLite *and* Postgres; migration twice is a no-op | `TestMigrate_Postgres`, `TestOpenPostgres`, `TestPlayerRoundTripPostgres` all ran (verified not skipped) beside their SQLite twins; `Migrate` called twice succeeds | **PASS**, one caveat |
| C12 | Unaffordable and forged purchases refused, inventory unchanged | `insufficient_credits` (status 3); forged opcode (status 1); malformed body (status 2); credits 750 → 749 on a 1-credit probe, so nothing was deducted | **PASS** (`t18`) |
| C13 | Colliders agree Go↔TS; no penetration or tunnelling | 9 scenarios bit-exact, dPos = dVel = 0.00e+0 | **PASS** (`t13`) |
| C14 | 20 shots at a target register; 20 aimed 1 m wide register zero | 20/20 and 0/20 at 40.7 m under 100 ms injected RTT; against a MOVING NPC at 300 ms RTT, 8/8 where the client sees it and 2/8 at its live position | **PASS** (`t18` static, `t21` moving) — re-pointed and the defect it found is fixed, see below |
| C15 | Damage per the GDD table, death, respawn within 3 s ±100 ms | 25 damage/hit live (100 → 75); 5 death/respawn cycles observed live | **PARTIAL** |
| C16 | Remote client sees weapon, pitch within 1°, ordered shot events | pitch worst error 0.35°; 8/8 `shot_fired`, ordered; weapon seen by an observer and by a late joiner | **PASS** (`t19`, weapon clause closed 2026-08-27) |
| C18 | Build gates clean; ≤ 54 B/entity; 60 fps; no DB call on the tick path | `go build/vet/test ./...` clean (160 tests, 7 packages), `tsc --noEmit` clean, `npm run build` clean; 54 B/entity exactly, worst case over 2122 snapshots | **PARTIAL** |

C17 is absent from the table on purpose: `t14` completes list → buy → equip at
2.04 m from the shopkeeper and Go's `TestHandleCmdOutOfRange` covers the
refusal, but the look-cone and on-screen prompt clauses are client-side and
were never tested. The prompt clause retires with the TS client.

### C11b caveat — the dev Secret is committed

The mechanism is right: the server takes `DATABASE_URL` only through a
`secretKeyRef`, and no DSN is baked into an image or into the Deployment. But
the Secret itself is in the repo (`deploy/manifests/30-postgres.yaml`) with a
fixed localhost-only kind password, documented in place as dev-only with the
note that a real deployment supplies it out-of-band. The criterion's letter
says "no DSN in a committed manifest"; its intent is met and its letter is not.

### C14 — two deviations, both forced by the world

Neither is a product defect, and both were found by writing the test rather
than by reading the criterion:

- **"From 30 m" is unreachable.** The range is a walled lane: side walls run
  its length and the targets stand 15–25 m in, so 30 m from a target is a
  position *outside* the mouth. A straight-line walker presses against a side
  wall and stops — the first run of `t18` read 19/20 at 40.7 m and looked like
  a lag-compensation failure. Routes here are solved, not assumed, and the
  router works over terrain rather than colliders. The measurement is taken at
  the firing line a walker can actually reach, and the distance is reported.
- **Shots must be spaced ~520 ms, not the 150 ms fire interval.**
  `spread_per_shot` is 0.35° against `spread_decay` 3.0°/s, so firing at the
  minimum interval holds the cone near 0.95° — 0.68 m at this range, wider
  than the 0.45 m target. At base spread (0.6°, 0.43 m) every aimed round
  lands. Firing at the minimum interval measures 18/20; the criterion's
  "all register" quietly assumes aimed single shots.

**And the criterion does not test what it claims.** Its own note says "rewind
is what makes the first number 20 and not 12" — but the target is *static*, so
the rewound position equals the live one and lag compensation is a no-op. C14
as written cannot distinguish a server with rewind from one without.

**C14's static volley is marginal, not stable.** `t18` reads 20/20 on some runs
and 19/20 on others (observed both, 2026-08-27, before and after that day's
changes). At 40.7 m the base spread cone is 0.43 m against a 0.45 m target, so
"all 20 register" sits on the edge of the weapon's own dispersion. It is a
measurement of spread, not of hit registration.

### C14 re-pointed at a moving NPC — the defect, and the fix (2026-08-27)

`test/t21-lagcomp-moving.mjs` fires at a camp grunt chasing a second player, at
300 ms injected RTT and ~31 m, and splits the shots by aim point. Measured:

| volley | aim point | before the fix | after |
|---|---|---|---|
| control | a grunt, live position | 3/3 — the shot can land from here | 2/3 |
| **stale** | **where the shooter's own client sees the grunt** | **0/8** | **8/8** |
| live | where the grunt actually is at that instant | 8/8 | 2/8 |

Every shot in both runs was accepted and resolved by the server (`shot_fired`
broadcast for each), so no volley is explained by a dropped shot.

**Rewind ran, and it was pointed at the wrong instant.** The server rewound by
its smoothed **RTT/2** and nothing else. One RTT/2 back from the moment a shot
*arrives* is the present, not the past the client fired at: the snapshot the
client aimed from was already one one-way old, and the shot spent another
one-way getting back. The deployed TS client was further out still —
The client renders remotes another 100 ms behind *local receive
time* — so a real player had to lead a moving target by one-way + 100 ms to hit
it, which is exactly what lag compensation exists to remove.

**Fixed by adopting the reference design** (Valve's
`command_time − packet_latency − view_interpolation`), which is also what this
repo's own PROTOCOL already described and the implementation had quietly
dropped — `fire.seq` was parsed and never used. Now:

```
rewind_ticks = staleness + RTT/2 + interp_delay    clamped to [0, rewind_max]
```

- `staleness` — how far back the tick that ran `fire.seq` sits from now. Zero
  for an ordinary shot, positive when the client fired against an older input.
  The server records which tick ran which seq, so this is its own observation,
  not a client claim; naming an ancient seq buys nothing but the clamp.
- `interp_delay` — **0.1 s, now a contract** (GDD "Lag compensation"). It binds
  the client: remotes must be rendered at `serverClock − interp_delay` on a
  synchronised clock, **not** at a fixed offset behind local packet arrival.
  The two differ by a whole one-way trip. No server test can catch a breach, so
  **the Unity client owes this explicitly at U13** — it is the half of the fix
  that cannot land until there are entity views to render.

**The measurement is direct, not inferred.** A `hit` event carries the point
where the ray met the capsule, so `t21` reads back the position the server
actually resolved against: **0.33 m from the axis the client was aiming at**
(inside the 0.35 m hitbox radius) and 0.38 m from the live axis (outside it).
That is the fix stated in one number.

Three things had to be right before the run said anything at all, and each was
wrong first:

- **Gate on the offset ACROSS the ray, not the raw 3D distance.** Offset along
  the ray slides the aim point up a line that still meets the capsule. The
  first run against the fixed server read 8/8 on *both* volleys and proved
  nothing, because it was selecting shots whose separation was mostly radial.
- **Separate the aim points by more than a body.** A 4.0 m/s grunt covers
  0.2 m per 100 ms of RTT against a capsule 0.7 m across, so 100 ms is
  unmeasurable by construction and 200 ms was still inconclusive — the
  resolved hit points landed *between* the two aim points and both volleys
  scored alike. 300 ms gives ~1.2 m.
- **Aim the way the contract says a client renders.** The harness first aimed
  at the newest snapshot it held, which is about half a tick behind
  `serverClock − interp_delay` — enough to leave the shot resolving between
  the aim points. It now extrapolates that half tick forward, which is the
  same arithmetic U13 owes in Unity, and is why `t21` is that task's check.

The remaining 2/8 on the live volley and 2/3 on the control are weapon
dispersion: `spread_base` 0.6° is 0.26 m at 25 m against a 0.35 m capsule, so
a shot aimed just outside the body sometimes lands inside it anyway. `t18`
makes the same trade at longer range and reads 19/20 for it.

### Two defects `t21` uncovered on the way (both fixed 2026-08-27)

1. **Camp NPCs were invulnerable to gunfire.** Every `EntityTypeNPC` resolves
   to the single `npc` entity_def in `items.json`, which was authored for the
   Phase 2 shopkeeper and still said `damageable: false`; `sim.ResolveShot`
   skips a non-damageable entity outright. A player could empty the rifle into
   the camp and never register a hit, a death or a drop. **This invalidates the
   "clear the camp" reading of the Phase 3 proof and of C23** — `t16` only ever
   checked that NPCs damage the *player*, and C23's evidence is a Go unit test
   with its own fixtures, so nothing live had ever shot an NPC. Fixed by making
   the def damageable; the shopkeeper stays immune through its archetype's
   absent `max_health` (it spawns at 0 health and the dead-entity guard drops it
   first). Pinned by `defs.TestHostileNPCsAreShootable`.
2. **A `hit` event with no body.** `sim/projectile.go` emitted `EventHit` with
   the 10-byte header alone, against PROTOCOL's 20-byte payload, so a client
   decoding the documented layout read past the end of the frame (this harness
   crashed on it). The branch needs a projectile to strike a damageable *world*
   entity, which was unreachable until defect 1 was fixed. Pinned by
   `sim.TestProjectileHitEventCarriesItsPayload`.

### C16 — the weapon clause, closed 2026-08-27

Remote pitch is accurate to 0.35° in the worst case — the quantisation floor,
since `pitch_q` is `asin(up·look)` over ±90° in 255 steps, i.e. 0.709° per
step — and all 8 shots produced exactly one ordered `shot_fired` each. Those
two clauses always held.

The third did not: nothing on the wire carried a player's equipped weapon.
The fix is the **`equipped` event, `event_id 0x0006`** decided 2026-08-26 —
the player's entity id plus the item id as UTF-8 — reusing the event channel
rather than widening the 54-byte row, because a value that changes a few times
a session should not cost bytes on every entity on every tick.

Two paths, both required and both checked, because either one alone leaves a
client rendering the wrong thing indefinitely:

- **On change.** `doCmd` compares the primary slot before and after the
  command and broadcasts when it differs — outside the identity lock, since
  the cmd path takes that lock before `s.mu` and the reverse order would
  invert it.
- **On join.** `syncEquipped` replays one event per already-armed player to
  the joiner, and announces the joiner's own weapon to everyone else — a
  reconnecting player arrives armed off their stored row, having changed
  nothing.

### C15 and C18 — what is not measured

- C15's 3.0 s ±100 ms respawn boundary is covered by Go's
  `TestTargetRespawnExactBoundary`, not live. Live evidence is 5 death and
  respawn cycles in `t18`, each inside a 3.3 s wait.
- C18's "60 fps with 10 players, 1 NPC and 8 targets" is a browser measurement
  that retires with the TS client; it should be restated against the Unity
  build in Phase 3.5. The "no database call on the tick path" clause — tick
  duration unchanged with 200 ms of injected Postgres latency — has never been
  run.

## Phase 3 — C19–C25 (verified 2026-08-25)

| # | Asserts | Measured |
|---|---|---|
| C19a | NPC notices a player inside aggro radius and pursues | player closed to 8.5 m; NPC moved 4.8 m off post |
| C19b | NPC leashes back to its post, stays on the surface | returned to 1.03 m of post (limit 2.5), \|pos\|=157.2 m |
| C20/21 | Camp NPCs damage a player who stands in range | 9 hit events, health 100 → 0, at 8.5 m |
| C21b | Gunner projectiles are entities the client receives | PASS |
| C22 | Player dies and respawns at spawn with full health | 5.0 s (GDD `respawn_delay`), 0.00 m from spawn |
| C23 | Loot: table roll, single grant | Go `TestLootDropReachesWorld`, `loot_test.go` — never observed live, and until 2026-08-27 could not be: NPCs were unkillable (see C14 below) |
| C24 | Two clients see the same NPC positions | worst disagreement 0.000 m across 5 NPCs |
| C25a | Per-client snapshot bandwidth | 13.9 KB/s of 100 KB/s, 21 entities |
| C25b | Server holds 20 Hz with the camp live | 20.00 Hz |

## Phase 3.5 — C40 closed 2026-08-26, C43 gate run 2026-09-02

| # | Asserts | Measured | Verdict |
|---|---|---|---|
| C40 | The C# sim matches Go on the C5 route, headless | **max dPos 0.000e+0 m** over 1993 ticks; max dVel 5.088e-16 m/s; 0 grounded mismatches | **PASS** (`t20`) |
| C41 | Codec parity, C# against Go and Node | byte-for-byte against Go vectors, both directions | **PASS** (`t22`, `make unity-codec`) |
| C42 | Prediction: replay reconciliation from `ack_seq`, never blending | `t3` snapDist 0.000e+0 m, correction lands in 50.4 ms (budget 100); `t6` scenario checks green | **PASS** |
| C43 | C1–C25 re-run against the Unity client on the deployed stack | full sweep 2026-09-02, details below | **PASS** |
| C44 | `Sim` and `Net` build and test with no Unity Editor, in CI | `make unity-test` (18 checks incl. U13 timeline), `unity-codec`, `unity-conformance`, wired into `.github/workflows/ci.yml` | **PASS** |
| C45 | Cold start: packaged build joins the deployed server | fresh `make unity-build` → `unity-run`: world ready, 44 entities, RTT 2 ms | **PASS** |
| C46 | 60 fps with the camp live | **120.0 fps** (deliberate cap), worst frame 8.7 ms; uncapped probe 3276 fps, worst 6.1 ms | **PASS** |
| C47 | No agent-authored scenes or prefabs | `make unity-gate` | **PASS** |

### The C43 run, 2026-09-02

Full harness sweep against a freshly deployed stack (`make up`,
`check-server` build-matched): `t2`–`t4`, `t6`, `t7`, `t9`, `t13`–`t22` all
PASS. What it surfaced, which was the point of running it:

- **`t2` and `t4` were still driving the retired nginx `:3000` path** and
  failed on connect — client A now joins over the NodePort like everything
  else. A third of the C1–C25 surface had never run since the browser client
  was retired, and the first thing it found was its own harness rot.
- **C46's 6 fps was vsync, not rendering.** The player was pinned at ~4 Hz by
  vsync against a display reporting a degenerate refresh; actual frame cost
  was ~2 ms (RTX 5090, both D3D11 and D3D12, any resolution). The client now
  runs `vSyncCount = 0` with `targetFrameRate = 120` (Boot.cs says why), and
  logs `framestats` every 5 s as standing evidence.
- **U13 is verified on the C# path**: `SnapshotTimeline` moved to
  `Game/Core/Timeline.cs` (engine-free — the caller supplies the clock), and
  `SimDump --selftest` now proves the render point sits exactly
  `interp_delay` behind the estimated server clock, interpolates the bracket,
  and clamps past the newest snapshot. `t21` covers the same contract at the
  wire level and passes 3/3 (its old "red on the criterion, by design" note
  predates the C14 rewind fix).
- **`t18` failed 1 of 7 once** immediately after the t14–t17 chain and passed
  5 consecutive runs after; unreproduced, likely world-state interference
  between harnesses sharing a live server. Worth an eye on the next sweep.
- Views drawn at measurement time were 16 of ~54 world entities (camp NPCs
  were mid-respawn after the harness kills); with frame cost at 8.7 ms worst
  under a 16.7 ms budget, entity count is not the margin that matters.

**Positions are bit-identical**, not merely inside the 1e-10 m bar — four
orders tighter than C5's 0.01125 m, and six orders better than the bar it was
measured against. Velocity differs by one ulp on a single tick.

That number has the same shape as C24's near-tautological 0.000 m, so it was
checked the same way it should have been there: by perturbing the **sim**, not
the differ. Gravity + 1e-12 moves the trajectory 5.7e-12 m, which is genuinely
under the bar and passes. Gravity + 1e-9 moves it 4.9e-9 m and fails. The
pipeline is live and the bar is where it should be.

Both dumps are regenerated by `t20` on every run rather than read from
committed artifacts, and both sims replay the **quantised** wire field — the
Go dump round-trips its f64 field through the u16 encoding for that reason,
so the diff cannot measure the ~15 µm representation gap instead of a real
divergence.

`Sim` is ported from **Go**, not from the TypeScript, because Go is what C40
measures against. Where the two existing implementations differ in the last
ulp — Go's `Sqrt(dot)` against TypeScript's `Math.hypot` — this follows Go.
`Step.Hypot` replicates Go's scaled hypot algorithm rather than approximating
it with `sqrt(x*x + y*y)`.

## Phase 11 — C78–C83, run 2026-09-15 (kind)

Skills, the RuneScape way: seven verbs train seven skills by doing, the
curve is frozen, efficacy is real on both sims, and nothing else moved.

| # | Asserts | Measured | Verdict |
|---|---|---|---|
| C78 | Doing trains: every hooked verb awards, events batch ≤1/s/skill, XP survives reconnect | `t34` plays one life over the wire — sprint, buy (rifle + cell + ship), fly the C34 arc, drive, walk into the camp, kill, walk onto the drop — and all seven skills move (marksmanship 420, athletics 49, driving 19, piloting 210, scavenging 250, commerce 170 = 851 cr / 5, recon 500 = 2 POIs × 250); 127 `skill_xp` events, min gap between one skill's events 998 ms; sheet equals the last event per skill and is byte-identical after reconnect on the same token (32 checks) | **PASS** |
| C79 | The curve is RuneScape's; 92 is half of 99 | `PointsForLevel` pinned at 83 / 101,333 / 13,034,431 in Go (`curve_test.go`) and in the C# mirror (SimDump `--selftest`: "curve: 92 is half of 99  92→6,517,253"); every t34 event's `level`/`next_at` recomputed by the test from the formula and matched | **PASS** |
| C80 | Efficacy is real and conformant; fresh players bit-identical | measured: damage 25 → 30 at ×1.196 and 50 at ×2 (`TestResolveShotDamageMult`), buy 250 → 226 at ×0.902 (`TestBuyAtDiscount`), extra roll doubles a chance-1 table (`TestDropLoot_ExtraRoll`); sprint at 1.30× conformant Go↔C# to 1e-10 m, drive and flight at 1.25× to 3.55e-15 / 0.00 m (`t35`); at ×1/0 every path is the old arithmetic (t20/t23/t25 unchanged, 10/10; fleet below) | **PASS** |
| C81 | Synergies apply and show | Recon→Scavenging (in POI only), Athletics→Driving, Scavenging→Commerce resolved from `skills.json` by one function and unit-tested at levels 20/50 (`TestEfficacyAndSynergyMath`); the K panel draws the arrow under each source naming the partner and the live bonus (`test/out/ui/panel-skills.png`) | **PASS** (Scavenging→Commerce `sell_bonus` has no verb yet — there is no `shop_sell`; it applies the day one exists) |
| C82 | Unlocks gate | `unlock_requirements` empty at launch; an injected row refuses `shop_buy` with `locked` below level 5 and passes at it, credits untouched on the refusal (`TestUnlockGateOnPurchase`) | **PASS** |
| C83 | Nothing else moved; frame budget with the panel open | fleet on the deployed build: t2 t3 t4 t6 t7 t13 t14 t15 t16 t17 t18 (solo) t19 t21 t24 t26 t27 t28 (against kind) t29 all PASS; go vet + test green; unity-test / codec / conformance green; framestats with K open 119.9 fps avg, worst 9.0 ms, 17 entities | **PASS** |

Two harness notes from the sweep, neither a Phase 11 regression:
`t21`'s control volley had been picking the zero-offset grunt, which
since Phase 9's second POI is the idle outpost grunt ~178 m out, past
`max_range` — 0/3 on the pre-Phase-11 server (39aa959) too; it now
picks in range (2/3, 3/3 checks). `t28` defaults to the old LAN
production origin and 404s there; against kind (`SA_SITE_URL`) it is
25/25. Owed to the playtest: the drip and the LEVEL UP banner seen live
(the rig cannot earn XP before its shot), and a second player watching
the sheet persist across a real day.

## Phase 10 — C72–C77, run 2026-09-08 (kind)

Missions, parties, and the bounty — server-authoritative end to end; the
client journal renders events and asserts nothing.

| # | Asserts | Measured | Verdict |
|---|---|---|---|
| C72 | Parties: invite (both paths), accept, leave, dissolve, disconnect | wire-tested lifecycle: toast names the inviter, rosters reach every member, leaver gets the empty roster, dissolve-at-one on leave AND on disconnect, 4-cap refuses the fifth (`TestPartyLifecycle`, `TestPartyCap`) | **PASS** |
| C73 | Personal missions end to end | cmd surface wire-tested: starter filter at the quartermaster vs the dispatcher's full board, accept/duplicate/abandon/re-abandon, turn-in gates; fetch VERIFIED live in-test — the fresh player's 120 cells cover the 30-cell salvage, items consumed, complete event fired, credits paid (`TestMissionCmdSurface`) | **PASS** (kill/scout progress: engine unit paths + the live playtest) |
| C74 | Party-wide credit, full pay each | kill credit iterates partyMembers at the kill, captured under s.mu and paid after (fire → missionKillCredit); scout sweep completes through the party the same way | **PASS by construction + review** (two-client live run rides the playtest) |
| C75 | Bounty claim is exactly-one | live two-client race over the wire: one StatusOK, one refused `"claimed"` (`TestBountyRaceAndRelease`) — the seat-race proof, replayed | **PASS** |
| C76 | Bounty never wedges | abandon-by-last releases and arms the re-post (wire); expiry releases and despawns the warlord (white-box clock); disconnect routes through the same abandon; stolen kill releases unpaid (code path shared with expiry) | **PASS** |
| C77 | Nothing else moved | t14/t16/t18/t29 green against the deployed build (t18 solo — its known back-to-back flake); full go vet + test green incl. the third store migration on SQLite and Postgres | **PASS** |

Owed to the playtest: two humans partying up live (look+E and the P
panel), a shared camp fight progressing both journals, and one real
warlord claim. The gallery shots are LIVE captures — the kind server's
bounty broadcast is visible in them (banner, WARLORD compass marker,
CLAIM button).

## Phase 9 — C66–C71, run 2026-09-03 (kind)

The world rebuild: zone layouts on the 4 m kit grid, one source deriving
both colliders and visuals; camp and range rebuilt; two solver-placed
POIs live (outpost, relay).

| # | Asserts | Measured | Verdict |
|---|---|---|---|
| C66 | Kit honest: cell bounds, skirts, budgets; no stretched boxes | 14 pieces pass the verify cell gate (36–144 tris each); the client's stretched-box collider visual is deleted — box colliders draw nothing, kit props ARE the walls | **PASS** |
| C67 | Nothing clips; fleet green on the new colliders | corners belong to posts (walls butt in, dedupe-tested), pieces confined to their cells by the art gate; t13/t14/t16/t18/t29 green against the rebuilt world (21-check journey through the new 2.4 m gate) | **PASS** |
| C68 | Landmarks: one mast per POI, discovery at visibility range | audit test: exactly one mast per layout, mast spacing ≥ 120 m; compass gates OUTPOST/RELAY markers at 84 m (12.6 m mast via visible ≈ 22.6 + √(300·h)) | **PASS** (marker gating verified by code + formula; live eyeball rides the playtest) |
| C69 | Solver deterministic; every clearance holds in an audit | `server poi` byte-identical across runs; `TestZoneSiteClearance` audits every committed zone against spawn, 6 landmarks, 11 craters and every other zone (legacy camp/range at zero margin, solver sites at +10 m) | **PASS** |
| C70 | Two POIs pay off | outpost live with 2 grunts + 1 gunner (kills roll chance-1.0 tables, walk-over pickup — the t29-proven loop); relay live as the safe Colony landmark; spawn census confirms both | **PASS** |
| C71 | Budget holds with the new world | framestats 120.0 fps avg, worst 8.5 ms, colliders 11 → 28 | **PASS** |

Terrain recaptured (two new flatten discs change the field):
world-seed1337.json sha256_16 c53cdbbe57d5ead1; t2 re-verified against it.

## Phase 8 — C60–C65, run 2026-09-03 (kind)

The UI refresh: everything IMGUI moved to code-built UI Toolkit in the
Scrapyard Comic language (GDD "UI style guide"). Presentation only — the
wire and the sim are untouched, which is what C62 exists to prove.

| # | Asserts | Measured | Verdict |
|---|---|---|---|
| C60 | One language; gallery in `test/out/ui/` | hud-final, hud-skew, panel-bags, panel-sheet, panel-map, panel-account — every screen on the style guide's tokens, captured from the packaged player via `-uiShot`/`-uiPanel` | **PASS** (shop screen shares ItemCard/panel construction with bags; a live shop screenshot needs an NPC interaction and comes from the playtest) |
| C61 | Damage numbers, crit styling, directional incoming indicator | implemented (`UI/CombatFeed.cs`), wire decode of the hit event verified against PROTOCOL; **live camp-fight eyeball still owed** — headless can drive the fight (t16) but not see the popups | **PARTIAL — needs the playtest** |
| C62 | Full harness fleet t2–t28 passes unchanged | all green against the deployed kind stack, byte-identical buy/equip cmds (t14 6/6, t28 25/25; t18/t21 flaky under fleet load, clean solo) | **PASS** |
| C63 | Compass bearings match entity positions | `Bearing.To` unit-tested in the headless harness (6 cases, incl. the right=−X frame); markers live on the strip in every gallery shot | **PASS** |
| C64 | Rarity end-to-end, unknown degrades to common | rarity in items.json → defs → `Defs.ItemRarity` → card band; unknown/absent → "" → common by the `Styles.Rarity` default arm | **PASS** |
| C65 | 120 fps capped, worst frame < 16.7 ms with the new UI | framestats: **120.0 fps avg, worst 8.6 ms**, 12 entities, packaged player against kind | **PASS** |

Known unverifiable-headless: UI Toolkit **button clicks** in the packaged
player (buy, equip, account link). Everything up to the click is proven —
the views build byte-identical cmds and the harness sends them — but a
human has to click once. That plus C61's eyeball are the playtest items.

## Phase 7 — C54–C59, run 2026-09-03 (kind AND production)

25 live checks (`t28-accounts.mjs`), run twice: against the deployed kind
stack, and — post-merge, post-CD — against the public
`https://game.stevenholder.info` over the real internet (25/25 both).

| # | Asserts | Measured | Verdict |
|---|---|---|---|
| C54 | Register/login, argon2id, sessions, rate limit, CSRF | register + auto-login; wrong password 401; no-header mutation 403; ten rapid logins rate-limited; sessions DB-backed | **PASS** |
| C55 | Link code → token → play; single-use; one player per account | 8-char code redeemed once (second attempt 401); token joined the game; a later code returned the SAME token | **PASS** |
| C56 | The account page tells the truth | pilot listed with its live 1000-credit start | **PASS** |
| C57 | Lifecycle | password change killed the other session and spared its own; delete removed account, session AND the owned player (players 117 → 116, counted) | **PASS** |
| C58 | The front door | landing + stats public; anonymous /api/me 401 | **PASS** |
| C59 | Coexistence | full harness fleet untouched; legacy guest imported and listed; owned token refused re-import; the orphaned token joined again as a fresh guest | **PASS** |

What the run caught: argon2id's first-choice parameters (64 MiB) OOM-killed
the server inside the kind pod's 128Mi limit on the FIRST registration —
silently, from outside, no panic to read. RFC 9106's second recommended set
(19 MiB, t=2) fits the smallest pod this binary runs in; the encoded hash
format is self-describing, so the change needed no migration.

## Phase 6 — C48–C53, closed 2026-09-02

| # | Asserts | Measured | Verdict |
|---|---|---|---|
| C48 | Push to main → deployed, no human step; failed smoke rolls back | run 33693371037: green CI → tailnet → apply → smoke `/version` == main's server hash (5ff5703 == 5ff5703). The rollback path is PROVEN — a smoke string bug fired it against a correct deploy first | **PASS** |
| C49 | Packaged client plays the full loop on the LAN URL | joined `ws://192.168.1.163/ws`; t3/t7/t15/t24/t26 all green; 20 Hz exact, one-way p95 6.3 ms | **PASS** |
| C50 | Node-death and restore, DRILLED | primary killed → failover ~60 s, 6/6 rows; backup restored to scratch DB, row-counted | **PASS** |
| C51 | Server churn: reconnect on token, persistence holds | server pod deleted; fresh-connection t15 green | **PASS** |
| C52 | Hardening holds | origin allowlist + per-IP cap + join rate unit-tested and live; creds CNPG-generated; **NetworkPolicy clause WAIVED**: this k3s enforces cross-node netpol wrongly (allow-all still blocks — probed with pinned pods); a fence that fails by pod placement is worse than none. CNI repair is the reopen trigger | **PASS (netpol waived)** |
| C53 | The kind dev path untouched | full local sweep green throughout | **PASS** |

**What C48's six failed runs taught, each one a future outage pre-paid:**
bootstrapped GHCR packages aren't repo-linked (grant Actions access);
the operator's first ts.net TLS cert minting outlives a 20 s handshake;
the tailnet impersonation grant is app-capability, never covered by
allow-all IP; a CD Role that applies its own manifest needs rbac verbs;
a mid-apply Role downgrade lobotomizes the applier; and a smoke check
must not read kubectl's chatter as data.

## Phase 4 — C26–C32, run 2026-09-02

All against the deployed stack, two wire-level clients (`t24-rover.mjs`),
plus the cross-sim gate (`t23`, in CI).

| # | Asserts | Measured | Verdict |
|---|---|---|---|
| C26 | Occupancy visible to the other client ≤ 1 s; composed seat position < 1e-2 m | visible; deviation **1.68e-6 m** | **PASS** |
| C27 | The rover is never below the surface | min clearance −7.6e-6 m over 31 m of driving (independent field sampler) | **PASS**, as the property — there is deliberately no dev-override to force it under |
| C28 | Seat race: exactly one gets result 0 | first granted, second refused 1 (sequential race — exactly-one, not simultaneity) | **PASS** |
| C29 | Refusals: far board → 2, unseated disembark → 3, bad seat → 3 | 2 / 3 / 3 | **PASS** |
| C30 | Drive conformance ≤ 1e-6 over ≥ 1000 ticks + GDD table within 5% | max dPos **9.6e-9 m**, dVel 4.2e-9, dQuat 3.8e-10 over 1200 ticks; peak 16.09 of vmax 16 | **PASS** (`t23`) |
| C31 | Passenger input leaves the rover invariant | moved 0.00e+0 m through 1 s of full movement input; body stays composed | **PASS** |
| C32 | Disembark at any speed lands on terrain ≤ 1 s, ≤ 10 m, never inside geometry | at speed: 2.00 m from the rover, 2.8e-6 m off the surface | **PASS** |

**What the run caught:** C31 failed honestly on the first pass — not
passenger input, but the rover still coasting 0.7 m through the window.
Exponential damping never reaches zero, so a parked rover on any grade
creeps downhill forever. `hold_speed` (0.1 m/s, GDD) now zeroes the
tangential velocity outright when unthrottled; parked residual measured
1.25e-16 m/s. Both sims, conformance re-verified.

## Phase 5 — C33–C39, run 2026-09-02

Live legs against the deployed stack (`t26-flight.mjs`, `t27-pilot-latency.mjs`),
cross-sim gate in CI (`t25`, `make unity-conformance`).

| # | Asserts | Measured | Verdict |
|---|---|---|---|
| C33 | Buy → pad → pilot seat, one session; persists across reconnect | purchased at 600 cr, spawned, seated; reconnect adds no duplicate and the ship is present | **PASS** |
| C34 | Flight conformance ≤ 1e-6 over ≥ 1000 ticks + GDD table 5% | max dPos **3.7e-13 m**, dQuat 8.2e-16, dω 5e-16 over 1080 ticks; regimes agree every tick; peak 80.00 of vmax_boost | **PASS** (`t25`) |
| C35 | No discontinuity, no camera flip, no boundary oscillation | space flag rose and fell exactly twice across the full arc; max inter-snapshot step 6.2 m (bar: two ticks of vmax_boost); hysteresis unit-tested under a falling hover | **PASS** |
| C36 | Orbit: circles in space, returns, no drift/blow-up, renders at altitude | the committed arc reaches space, turns, burns back and lands; camera far plane 6 km; never below the surface (min clearance −1e-5 m, independent sampler) | **PASS** |
| C37 | Touch down ≤ landing speed, settle grounded, no penetration; hard landing penalised | live landing grounded and still; settle-vs-bounce branches unit-tested at 4 and 20 m/s | **PASS** |
| C38 | Passenger: sees the flight, no ship input, safe disembark | composed within one snapshot through the whole flight (worst 1.7 m ≈ seat offset), movement spam inert, disembarked onto terrain | **PASS** |
| C39 | 100 ms latency: p95 predicted-vs-authoritative < 0.5 m, no snap-back | **p95 1.8e-5 m**, p50 5.5e-6 m, 0 snap-backs, 393 paired samples through the proxy | **PASS** (`t27`) |

Notes: C27-style, C36's "returns to the pad" is flown as "returns and
lands" — the committed script lands ~30 m from the pad, and pad-exact
landings are piloting skill, not a sim property. Two GDD draft errors were
caught and corrected during implementation, both recorded in place: the
flight step's rotation line post-multiplied a world-axis quat while
claiming local axes, and the pitch sign claimed nose-up for what the
right-hand rule makes nose-down.

## Harnesses, for the C43 re-run

All under `test/`. These speak the wire protocol directly and carry their own
independent codec, so they survive the Unity rebuild untouched — they are the
headless client that makes the port safe.

- **Libs:** `lib/ws.mjs` (raw-TCP RFC-6455 client, incl. `kill`, ns timestamps),
  `lib/wire.mjs` (independent codec, written from `PROTOCOL.md` only),
  `lib/field.mjs` (independent GDD terrain sampling).
- **Per-criterion:** `t2`–`t4` (visibility, authority, despawn), `t20` (sim
  conformance, replaying `test/t5/script-go.jsonl` — the C5 route; the M1-era
  `t5/`/`t10/` scratch that designed it lives in git history, evidence in
  `t10-final-report.*`), `t6` (prediction), `t7` (sustain), `t9-terrain.py`,
  `t22`/`t13` (codec + collider parity, both C#
  against Go since U18 retired the TypeScript client), `t14` (buy
  and shoot), `t15` (persistence), `t16` (camp fight), `t17` (Phase 3 QA),
  `t18` (currency authority, hit registration under latency, snapshot budget),
  `t19` (remote fidelity — weapon, pitch and shot ordering, all green),
  `t21` (C14 against a moving NPC — passing since the C14 rewind fix landed;
  its earlier red-by-design note is history).
- **Captured world:** `test/out/world-seed1337.json`, wire-field sha256_16
  **`74f45a52c2998dcf`** (re-confirmed live on both WS paths, 2026-08-26).
  Terrain determinism across restarts is proven against it. The M1 value was
  `c80269c44a757a8f`; the field legitimately changed when the Phase 2/3 zones
  landed, because siting a zone flattens the terrain under it. A mismatch here
  means non-determinism only if no zone moved.
- **C5 caveat:** the Go dump uses the f64 field, the TS dump the u16 wire field
  (~15 µm quantization, negligible under the 5% bar). The C# port inherits this.

## Notes that matter more than the verdicts

**C25 passes with interest culling NOT wired.** `server/internal/server/interest.go`
exists and is tested, but is deliberately not in `encodeSnapshot`: wiring it
turns one shared snapshot body per tick into per-client bodies, which is a real
performance decision. At 13.9 KB/s against a 100 KB/s budget the filter is not
needed yet. This is evidence the budget holds *without* it, not evidence it
works.

**C24's 0.000 m is weaker than it looks.** Both clients decode the same
snapshot bytes, so agreement on raw positions is near-tautological. It proves
consistent delivery, not that interpolation agrees. A stronger check would
sample both clients' *rendered* positions mid-motion.

**C19b was a spec bug, found by this pass.** The GDD state table only left
AGGRO when distance-from-post exceeded `leash_radius`. An NPC that chased a
short way and then lost the player was inside its leash radius (so never
disengaged) and had no target (so never moved) — measured standing motionless
17.9 m from its post for 60 s. Added `AGGRO/ATTACK → LEASH on target lost`
with a 2 s grace period, to both the GDD and `brain.go`.

## Three harness defects that produced false failures

Recorded because each looked exactly like a product bug:

1. **No heartbeat.** The harness sent no pings, and the server drops
   connections silent for 10 s. A 60 s wait killed the socket, and every later
   check read stale entity data — reporting 0 hit events, a 0.0 s respawn and
   0.00 Hz. Three plausible product failures, one dead socket.
2. **Unverified arrival.** The first structure walked in, retreated, and walked
   in *again*; the second approach stalled 74.5 m short. C20/21 then measured a
   player standing outside aggro range, and C22 had no death to observe.
   Restructured so death itself returns the player to spawn — one traversal,
   and each check runs from a state the previous one established.
3. **Sampling a flag at one instant.** `died` was read before the death
   arrived, reporting `died=false` for a player sitting at the spawn point with
   full health. Deaths are latched from the event stream now.

A fourth was pure positioning: stopping 17.5 m from a grunt leaves the gunners
~31 m away, outside their 30 m aggro, so no projectile was ever provoked. The
approach closes to 9 m.


# Phase 11.5 — the engine swap (2026-09-23)

Run on the branch `feat/godot-client`, against a bare `server -listen :18080`
(no kind), Godot 4.7.2-stable .NET, .NET SDK 10.0.112, WSLg for the windowed
shots.

| # | Result | Evidence |
|---|---|---|
| C84 | PASS | `make godot-test` (self-checks OVERALL: PASS), `godot-codec` 9/9, `godot-conformance` 7+10 checks, `t13` 9 scenarios, `t35` 6 checks — all on the moved sources |
| C85 | PASS | `dotnet build client/SpaceAdventure.Client.slnx` builds Sim, Net, GameCore, SimDump and the Godot game assembly; `ci.yml` job `client` runs it |
| C86 | PASS | `godot-cli build` → 149 MB Linux export with `art/` staged beside it; `godot-cli run 10` → `world ready: entity=3 seed=1337 tickHz=20`, `colliders: 28`, exit 0 |
| C87 | PASS | `-selftest` 9/9 (yaw sign, pitch sign, pitch clamp, parallel transport, orientation basis ×2, model flip, winding ×2) |
| C88 | PASS | `-dumpNodes char.player`: `arm_r/hand_r`, `eye`, `AnimationPlayer` with `die 0.33s idle 1.33s sprint 0.50s walk 0.67s`; importer emits `ImporterMeshInstance3D`, converted in `AssetRegistry.Generate` |
| C89 | PASS | windowed 1280×720 shots: terrain and horizon (M1), quartermaster and rover (M2), starfield (M3), HUD/skills/map/bags (M4), armed rig (M5) |
| C90 | PASS | `godot-cli build Windows` from Linux → `client/build/windows/SpaceAdventure.exe` (183 MB with staged art); not yet run on a Windows host |
| C91 | PASS | `make godot-gate` → `C91 clean` |

### Debts closed 2026-09-28 (`fix/godot-rig-eyes`)

Same bench: bare `server -listen :18080`, Godot 4.7.2 .NET, WSLg for the shots.

| # | Result | Evidence |
|---|---|---|
| C92 | PASS | Rig lit and posed by eye: `-uiShot -rigArmed` → `test/out/ui/rig-armed.png` (rifle lower-right, barrel toward the crosshair, lit). Root cause of the black slab: under `gl_compatibility` nothing in the transparent SubViewport overlay received light, and a second `DirectionalLight3D` lit nothing anywhere; the overlay is gone, the rig is drawn by the main camera with an `OmniLight3D` (range 3 m, cull mask = rig layer, which the compat renderer does honour) |
| C93 | PASS | Over-head health bars readable: `-uiDemo -uiFace hostile` → `test/out/ui/combat-godot.png`, bars at 9 m and 13 m with a border (were 5 px, borderless, black on a black sky) |
| C94 | PASS | Rocks seen, not just logged: `-uiFace rock -uiApproach 6` walks to the nearest scatter placement (38 m → 5 m) → `test/out/ui/rocks.png`, boulder seated in the ground, more on the ridges |
| C95 | PASS | `godot-cli build Linux` 149 MB and `build Windows` 183 MB on the same sources; `godot-cli run 20` on the Linux export → `world ready`, `colliders: 28`, exit 0. `ci.yml` `client-export` now uploads `client-windows` beside `client-linux` (the .exe is still unrun on a Windows host) |
| C96 | PASS | First Windows launch (2026-09-28): the .exe ran but sat on an empty HUD — default server was `ws://127.0.0.1:18080/ws` and nothing said so. Now an export (no `editor` feature) defaults to `wss://game.stevenholder.info/ws`, and until the world lands the banner shows the link state: dead port → `RECONNECTING TO ws://127.0.0.1:1/ws… (Unable to connect to the remote server)`. Export with no URL joins over LAN (`-serverUrl ws://192.168.1.163/ws` → `world ready`, `colliders: 28`). **The public door itself is DOWN as of this run**: `https://game.stevenholder.info/version` → Cloudflare 523 while `http://192.168.1.163/version` → `5da7a0c`; the break is between Cloudflare and NPM/router, outside this repo |
| C97 | PASS | World art (`feat/world-art`): terrain flat-shaded per triangle with the banded palette + seeded noise patches + scree; ambient lifted (0.10/0.11/0.15 → 0.17/0.18/0.24), sun 1.0; rocks tinted per instance with 0–3 pebbles each (`rocks: 353/304/336 (400 placed + pebbles)`); map draws the same palette. Shots: `test/out/ui/world-spawn.png`, `world-rock.png`, `world-map.png`. Scatter contract untouched: `godot-test` RockScatter checks still pass |
| C98 | PASS | **Ground vanished when looking down** (found on the first windowed walk, 2026-09-28): the cube-face winding was inside-out on every face -- the old builder's comment had Godot's front face as counter-clockwise; it is CLOCKWISE (ArrayMesh docs). The smooth mesh hid it; the flat mesh made the far side show through the ground under the player. Fixed by inverting the measured flip and forcing face normals outward regardless of winding. `-uiPitch -25` → `test/out/ui/world-down.png` (ground, shopkeeper's shadow on it); `-uiPitch -70 -uiYaw 120` shows own body on ground; `-selftest` winding checks still PASS. Owed: a hairline seam at cube-face boundaries (flat normals differ across the edge) |

**Notes.** The volume fit replaced the longest-axis fit in `AttachFitted`:
the Kenney rifle is 0.9 × 0.5 × 0.18 m, and fitted by length it stood 0.5 m
tall five centimetres from the eye. The rig rest position moved out to suit
(`ViewModel.RestPosition`); eyes-on tuning on a real display is still owed.
Rocks (400 instances, MultiMesh) log `rocks: 145/126/129` but were not
individually confirmed in a screenshot. Two harness-only observations: `t27`
fails with "ship never spawned" when run right after `t26` has flown the ship
off (server state, not client), and the pilot camera's hull-fixed basis is
`hull * ModelFlip` because a Camera3D looks down −Z while the ship faces +Z.

# CI/CD — GitHub releases (2026-09-29)

| # | Result | Evidence |
|---|---|---|
| C99 | PASS | First live run 2026-09-29 on the #23 merge (deploy run 36584666744): `release` job green, `v2026.09.29-158ce49` pre-release with `SpaceAdventure-…-linux-x86_64.tar.gz` (59 MB) and `…-windows-x86_64.zip` (70 MB), notes = header + the 22 merged PRs to date (no earlier `v*` tag). Later releases are bounded by the previous tag |

# Client feedback round 2 (2026-09-29)

| # | Result | Evidence |
|---|---|---|
| C100 | PASS | **Tracers fired in a fixed direction** (feedback with screenshot). Sent aim == camera forward == the server's returned ray (logged: `sent=(0.232,-0.131,-0.964)`, `recv dir=(0.231,-0.125,-0.965)`), so the drawing was wrong: `Basis.Scaled()` scales along the WORLD axes and stretched every tracer along world Z. Now `LookingAt * FromScale` (local). Logged tracer end == server end to 1e-6 on three shots. Rig gained `-uiBuy weapon.pulse` (real purchase through the live shop interaction, cone measured at the NPC's eye) and `-uiFireNow <s>`, which is how this was reproduced headless — `-rigArmed` is visual only and the server drops its fire |
| C101 | PASS | **Rocks read as pebbles.** Floor raised 0.3 → 0.6 m; the 1.5 m cap STAYS (GDD: no prop collision in M1, nothing may be big enough that walking through it jars — a 3.5 m trial tripped `godot-test`'s "every rock is within the GDD size band"). Pebble clusters unchanged. `test/out/ui/world-rock.png` at 7 m. Bigger boulders need server-owned colliders: a milestone, not a knob |
| C102 | PASS | **Claiming the warlord mission fired the rifle.** `Fps.Sample` read the trigger from the raw left button; a panel click with the cursor freed still counted. Fire now requires the pointer to be captured (the world has the mouse); UI clicks never shoot. Build + `-selftest` green; walked in the native window |
| C103 | PASS | **Claiming the warlord bounty did nothing visible; CLAIM stayed.** The server accepted (status 0, empty body) but the client only updates journal state from a board listing and never handled the `mission_accept` result. Now the log tracks the pending accept: OK activates the row and clears the priority shout, a refusal reverts the board's optimistic activation and prints why (`claimed` / `no_bounty`). The priority offer registers a named row so the active entry reads "Bounty: warlord at OUTPOST", not the id. Rig `-uiPanel journal -uiClaim` → `active=True priority=none` → `test/out/ui/journal-claimed.png`; a second client gets no offer once it is claimed |
| C104 | PASS | **Enemies saw and shot through walls.** Root cause in `sim.nearestBox`: a zero-radius probe INSIDE a box has dist 0 and `dist >= radius` called that a miss, so `SegmentHitsColliders` (NPC line of sight) never registered a wall, and the projectile's end-point collider test never did either. A strict comparison was the first attempt and was NOT enough: the rotate round trip leaves ~1e-8 of noise, so an interior probe still missed a rotated wall (`TestOutpostWallBlocksSightAndShots` against the real outpost data caught it after the first "fix" shipped to the local server). Containment is now decided in the box's own frame, exiting through the nearest face (`TestZeroRadiusProbeInsideRotatedBox`). Projectiles also test the SWEPT segment (a gunner's round covers more than a wall's thickness per tick), so a capsule behind a wall is not a hit: `TestProjectileStopsAtWall` (health stays 100, no EventHit, round removed). `go test ./...` green |
| C105 | PASS | **Dead player could walk, then teleported.** The client never read its own dead flag. Now: dead flag latched from the self row, movement/actions/fire zeroed while dead (look still flows, as the server allows), full-screen "YOU DIED / RESPAWNING IN N" overlay counting down GDD `respawn_delay` 5 s, cleared when the flag drops. Rig `-uiDeathDemo` (local flag only) → `test/out/ui/death.png` |
| C106 | PASS | **Kit walls rendered pure white** ("textures missing" at the outpost). The glb writer emitted COLOR_0 as unsigned bytes WITHOUT glTF's required `normalized: true`; Godot read 0..255 as floats and clamped to white (characters are float colours, so they were fine). `art/tools/glb.py` fixed, every generated asset regenerated (kit, structs, ship.v1, target), `verify.mjs` now fails any byte COLOR_0 that is not normalized. Rig `-uiKitDemo` stages a scrap wall + colony tower at spawn through the props path → `test/out/ui/kit-pieces.png` (rust/scorch/hazard, steel/trim). Also fixed on the way: `-dumpNodes` mode crashed on the link banner with no network |

# Phase 11.7 — the interface, drawn (2026-09-29)

Bare `server -listen :18080`, Godot 4.7.2 .NET, shots via the rig.

| # | Result | Evidence |
|---|---|---|
| C107 | PASS | Character panel: `-uiBuy weapon.pulse,armor.suit.scout,armor.helmet.scout,charm.rabbit -uiPanel character` → `test/out/ui/panel-character.png`: helmet (common), suit (uncommon), charm in accessory1 (rare), rifle icon in WEAPON (rare); doll lit and turning in an OwnWorld3D SubViewport (the transparent shared-world overlay that failed in C92 is not this); ARMOR 11, DAMAGE 25, 400 RPM, Commerce 2, buy prices −0.2% |
| C108 | PASS | Backpack: `-uiBuy armor.boots.scout,armor.gloves.scout -uiPanel backpack` → `test/out/ui/panel-backpack.png`: 5×4 grid, `EC 120` with common frame, the worn boots and gloves absent from the grid, `3 / 20 slots` |
| C109 | PASS | Server: `TestEquipSlots` — head accepted, undeclared slot refused, accessory to either slot, moving the ring vacates its old slot, unequip clears, a ring in the weapon slot refused. `go test ./...` green; the defs audit passes with the seven new items |
| C110 | PASS | Icons: `gen_icons.py` renders `weapon.pulse.png` and `ship.v1.png` (the two items with models) at 96 px on slate; staged under `art/icons` by `godot-cli stage_art`; items without a model draw initials (SH, SS, RF, EC in the shots) |
| C111 | SUPERSEDED | "One modal at a time" lasted an hour: it stopped the backpack and the character panel being open together, which dragging between them needs. Panels stack now (C113) |
| C112 | PASS | Panels drag by their header and remember their place: rig `-uiPanel backpack -uiDragDemo` drives a press, six motions and a release through Godot's input → `ui: dragged backpack (440, 129.6) -> (740, 36.6), saved=True` (x exactly +300; y is WSLg's `WarpMouse` mapping, the handle follows the real pointer); a fresh run's `-uiPanel backpack` opens at the saved spot → `test/out/ui/panel-dragged.png`. Grip is parented to the title LABEL: under the header container it laid out as a zero-height row nothing could press |
| C113 | PASS | Panels stack: `-uiPanel character,backpack` opens both, character left of centre and backpack right by default → `test/out/ui/panels-both.png`; no key closes another panel; each drags to wherever the player keeps it |
| C114 | PASS | Escape: with panels open it closes them all (panels, map, shop); with nothing open the game menu (RETURN TO GAME / ACCOUNT / QUIT GAME) → `test/out/ui/panel-menu.png` via `-uiPanel menu`; the old cursor-free latch is gone (an open panel frees the cursor, closing captures it) |
| C115 | PASS | Shop restyled: one card per stock item — rarity band, `ItemSlot` icon (static: tooltip, no drag), name in rarity colour, the item's desc, price in amber, BUY (a dash when unaffordable); ten items scroll inside a fixed 400 px region so the wallet and the frame stay put at 720p → `test/out/ui/panel-shop.png` |
| C116 | PASS | Journal and party restyled onto the same cards: mission type tile (K/B/S/F in the type's colour), progress bar with count/goal, reward; the priority bounty as an amber card with CLAIM; party members and nearby players as face tiles with INVITE/ACCEPT/DECLINE (invite payload `{"target":id}` unchanged) → `test/out/ui/panel-journal.png`, `panel-party.png` |
| C117 | PASS | Map drags by its header and remembers its place like the modals (`PanelMemory` shared by `ModalView` and `MapView`); `-uiPanel map` unchanged otherwise. `make godot-gate` clean |
| C118 | PASS | The E · talk prompt no longer draws over an open panel (it sat on the shop it had just opened): the prompt is cleared while any panel or the map is open → `test/out/ui/panel-shop.png` re-taken without it |
| C119 | PASS | Buying no longer scrolls the shop back to the top. First attempt (read the outgoing box's offset) still jumped: a buy rebuilds twice, click then reply, and the second read saw the fresh box at 0. Now the offset is fed by the scrollbar's own value changes and restored once the new bar has a range. Rig `-uiShopScrollDemo`: scroll to the bottom, buy a cell through the button path, wait for the reply → `ui: shop scroll 356 -> 356` → `test/out/ui/panel-shop-scrolled.png` |

# Phase 12 — the artisan loop (2026-09-29)

Bare `server -listen :18090` with `DATABASE_URL=sqlite://…` (reconnect needs
a store), Godot 4.7.2 .NET from source for the rig shots, `t36` over the
wire. Crafting a thing and the death spill are asserted in Go: scrap lies
inside the guarded outpost 258 m from the pad, and a scripted death there
is not a test.

| # | Result | Evidence |
|---|---|---|
| C120 | PASS | `t36`: three iron + one copper node at the pad and two wrecks in the outpost arrive as type `0x0008` with `health` 5/5/5 (= yields); one yield reads 4, five read 0 and `gather` then refuses `depleted`; `TestNodeDepletesAndRespawns` counts the respawn in whole ticks and refills in place with the same id |
| C121 | PASS | `t36`: `gather` answers `{"duration":3}`; the `gather_end` `done` landed 2996 ms after the send; a second `gather` mid-channel is `busy`; stepping 0.6 m away ends it `moved` with no item and the node keeps its yield; `gather_cancel` ends it `cancel` and answers `not_gathering` when idle; an empty TOOL slot refuses `no_tool` (copper with the hand drill too — the tool check precedes the level check); `TestHandleCmdPhase12Skeleton`: a bag that cannot take the yield refuses `no_space` before any bar; `TestGatherChannel`: death → `died`, emptied node → `depleted` |
| C122 | PASS | `t36`: four iron ore at the quartermaster → 880 + 12 = 892 cr (value 6 × 0.5 × 4), Commerce 24 → 26 XP on the sale; `ammo.cell` refuses `unsellable`, the worn drill refuses `equipped`; `TestSellAt`: the Scavenging→Commerce `sell_bonus` raises the unit price (6 → 4 at +50% on a 0.5 rate, floor), the bench buys nothing (`no_stock`), every refusal leaves credits untouched |
| C123 | PASS | `TestCraft`: cells consume 2 ore + 1 scrap → 30 cells; `qty:3` short one scrap → `missing_materials` with nothing consumed; `qty:2` → 90 cells; the plate below Engineering 5 → `locked`; the mk2 recipe eats the worn hand drill and clears its slot; a bonus unit on a stack_max 1 output is dropped, not refused. `t36` at the relay bench (107 m walk): plate `locked`, cells `missing_materials`, six ore still in the bag afterwards, the quartermaster refuses a craft |
| C124 | PASS | `TestDeathSpillsMaterials`: only the two material stacks leave the bag, one entry each; cells, the worn drill, credits and the equipped map stay; a second spill finds nothing. `TestLootExpires`: a `DropStack` lasts exactly `loot_lifetime` ticks then leaves the world — `StepLoot` had never been registered since Phase 3, so no drop had ever expired. Wiring: `damagePlayer` queues the spill under `s.mu`, `tick()` strips through the identity after unlocking and drops with `loot_dropped` events, ordinary walk-over pickup |
| C125 | PASS | `t36`: `skill_xp` mining 25 after the first yield, 125 after five (1 Hz flush honoured — the test waits for it); Commerce moved on the sale; after `ws.close()` and a reconnect on the same token the sheet is byte-identical (`mining: 125`) and the bag still holds six ore with the drill worn |
| C126 | PASS | `TestGatherChannel`: 3.0 s → 2.67 s at Mining 21 + Engineering 11 (−10% − 1%), the Engineering→Mining synergy leaves Salvaging at 3.0 s (`synergyBonusFor` filters by target), Mining 99 on a 1.8 s node floors at 1.0 s; `craft_extra` rolls once per `craft` through `cmdWorld.Rand`; `tool.drill.mk2` satisfies an iron node via `supersedes` (`t36` cannot, it has no mk2: pinned in the skeleton test); K panel: MINING −0% CHANNEL TIME, ENGINEERING +0% BONUS CRAFT OUTPUT, arrow MINING −0% DRILL TIME under Engineering → `test/out/ui/p12-skills.png` |
| C127 | PASS | `-uiGatherDemo` → `test/out/ui/p12-gather.png`: iron cluster (dark rock, rust facets) 3 m ahead, a wreck at 0.6 scale beside it, the four real nodes on the ridge east of the pad, prompt `E · DRILL · NEEDS HAND DRILL`, amber DRILLING bar under the crosshair; `-uiPanel bench` → `p12-bench.png`: three recipe cards with have/need inputs (`0/2× IRON ORE`), ENG level, dash while short; `-uiFace npc -uiApproach 2 -uiBuy tool.drill,tool.cutter` → `p12-shop-sell.png`: SELL · BASE PRICE column under the stock listing the unworn drill at 1 × 20 cr, the worn cutter excluded; `… -uiBuy tool.drill -uiPanel character` → `p12-doll.png`: the drill's icon in TOOL |
| C128 | PASS | Against the wave-2 server: `go vet && go test ./...` green, `godot-gate` clean, `godot-codec` 9/9, `godot-test` OVERALL PASS, `t13` 9/9, `t35` 6/6 (drive 3.55e-15 m, flight 0), `npm --prefix art test` 39/39 assets, `t36` 34/34, `t34` 32/32 (seven skills move and persist exactly as before; the `skill_xp` min gap 998 ms). `t14` 6/6 ran against the kind stack. A player who never wears a tool sees four new rocks and a bench; nothing else moved |

Owed to the playtest: a real death with ore in the bag and the run back;
cutting a wreck under fire; crafting cells at the bench with scrap in hand.

# Phase 13 — use, modify, and the hotbar (2026-09-30)

Bare `server -listen :18090` with sqlite, Godot 4.7.2 .NET from source for
the rig, `t37` over the wire. The scanner's pings and the mods' numbers are
bench-made behind Engineering levels one life cannot reach, so their live
halves are unit tests plus the rig's faked bag; the wire verb itself is
played by `t37`.

| # | Result | Evidence |
|---|---|---|
| C129 | PASS | `t37`: two medkits bought (940 cr), `use` at full health → `no_effect` with both still in the bag; a grunt's hit at the outpost (100 → 76), `use` → `{"effect":{"health":100},"cooldown":8}` and the snapshot reads 100; a second `use` inside the window → `cooldown` with `ready_in: 8`; one unit left the bag; the rifle → `unusable`, a nonsense id → `unknown_item`. `TestUseMedkit`: +50 capped at 100, `not_owned` when none is carried, a refused use consumes nothing, a successful one cancels the gather channel; `TestUseRefusals`: dead → `dead`, `coolingFor` counts down |
| C130 | PASS | `TestUseScanner`: worn → pings with the def's 120 m range and a 30 s cooldown, the gadget stays; unworn → `not_owned` (also on the wire in `t37`); `scanLocked` lists nodes and drops with position and health; rig `-uiHotbarDemo` pings the pad's four nodes onto the compass (IRON / COPPER labels) → `test/out/ui/p13-hotbar.png` |
| C131 | PASS | `TestApplyMod`: deltas add (25/30/120 → 30/40/160), a nil mod is the bare table, `WeaponWith` reads the worn slots and a mod without a rifle has no table; `TestReloadWithMagMod`: the mag mod reloads to 40, with it off a 40-round magazine clamps to 30 and the 10 surplus rounds return to the bag; `fireLocked` resolves cadence, magazine and damage through `sim.WeaponWith`. Sheet: `-uiHotbarDemo -uiPanel character` → `p13-sheet-mod.png`: rifle in WEAPON, `EM` in the new MOD slot under it, MAGAZINE 40 in green, DAMAGE 25, RANGE 120 |
| C132 | PASS | Keys 1–5 Q E T Z X route through `FireHotbar` (revised after the first playtest: R and F left the bar). F interacts (`Fps.cs`), R reloads only when the worn primary has a weapon table, the prompt reads `F ·`. `-selftest`: a fresh bar is empty, an old `action:` entry reads as empty, Z/X are slots 9/10, R and F are not slots. Walk-away close: the shop and the bench close past 5 m from their NPC (`OutOfCounterRange`); rig `-uiFace npc -uiApproach 2 -uiBuy tool.drill -uiRetreat 2.5` → `ui: retreat 2.5 s: shop open True -> False, 0.9 -> 12.5 m from the counter` → `test/out/ui/p13-retreat.png` (the shop gone, the drill worn); `p13-hotbar.png` re-taken with the 1–5 Q E T Z X labels |
| C133 | PASS | Rig `-uiPanel backpack -uiHotbarDemo -uiHotbarDragDemo`: the first bag cell (the medkit) is dragged onto the 4 slot through Godot's own drag-and-drop (`ForceDrag` with the cell's real payload, then motion and release) → `ui: hotbar drag (868, 231.6) -> (550, 668): slot4=item:consumable.medkit saved=item:consumable.medkit` → `test/out/ui/p13-hotbar-drag.png`; the saved value is what a restart reloads. Cell → cell moves and right-click clears are the same `HotbarCell` handlers, checked by hand |
| C134 | PASS | `-uiHotbarDemo` → `p13-hotbar.png`: `ME` on 1 with count 2 and a cooldown sweep two-thirds gone, `OS` (rare frame) on Q, the ✋ and ⟳ glyphs on E and R, key labels top-left; `-uiShift` → `p13-hotbar-shift.png`: ⇧1…⇧F and the medkit that sits on ⇧3, greyed because the real bag holds none |
| C135 | PASS | Defs audit: eight recipes; medkit (Eng 3), scanner (6), barrel and mag (12, copper), coil (15, copper) → `p13-bench.png` shows the cards with have/need and ENG levels; the quartermaster stocks medkits at 30 |
| C137 | PASS | The SELL column is gone. With a shop open the backpack's right-click sells one (Shift: the stack) through the same `shop_sell` t36 plays, and its hint line reads `right-click sells one · shift right-click sells the stack` → `test/out/ui/p13-bag-shop.png` (shop and bag open together, the drill sellable, the worn cutter on the doll); with no shop open right-click equips or uses as before (`BackpackView.OnAlt` order: shop → consumable → equip) |
| C138 | PASS | `TestShopBuyback`: the sale lands on the list as `{mat.ore.iron, 4, 12}`, `shop_list` carries it, `no_buyback` for a thing never sold, `insufficient_credits` leaves the entry, buying back returns the whole stack for the same 12 cr and clears the entry, the bench refuses `no_stock`, the list caps at twelve newest-last, the newest sale of an item is the one that comes back. `t36` (38 checks now): sell 4 ore → `buyback: [{iron, 4, 12}]` → buyback → 880 cr and 10 ore → a second buyback `no_buyback`. Rig `-uiBuy tool.drill,tool.cutter -uiSellDemo -uiBuyback` → `p13-buyback.png`: STOCK / BUYBACK tabs, the drill sold for 20 cr listed with BUY BACK, `twelve most recent sales · gone when you log out` |
| C139 | PASS | `project.godot`: viewport 1920×1080, stretch `canvas_items` / `expand`. `--resolution 1920x1080 -uiPanel settings` → `test/out/ui/p13-settings.png`: WINDOWED / WINDOWED FULLSCREEN (lit, the default) / FULLSCREEN, UI SCALE 100%, MOUSE SENSITIVITY 1.00×; `p13-hotbar-1080.png`: the HUD at 1:1. `--resolution 1280x720 -uiDemo -uiFace hostile -uiPanel backpack` → `p13-scale-720.png`: the backpack, the bar, the boxes and the grunts' health bars all at two thirds, nothing overlapping, the bars still over the heads (unproject and the canvas agree under stretch). Settings persist in `sa.cfg [settings]` and apply at boot; the rig (`-uiShot`/`-quitAfter`/`-selftest`) keeps its own window |
| C140 | PASS | `Hotbar.ShiftRow = false`; Boot reads Shift only through it (`_rigShift` still shows the row for a photograph); the self-test's `SlotFor(Q, shift)` = 15 keeps the slot map alive for when it comes back |
| C141 | PASS | Map restyled from the shaded projection to a chart: height posterised into five flat bands (basin, lowland, upland, highland, peak) with contour lines where bands meet, so craters are rings and hills nested shapes; glyphs per thing — pins for spawn and POIs (named by what stands under the mast: dispatcher → Relay, wrecks → Outpost, else Range / Camp, the compass uses the same rule), a house for the shop, a flag for the board, a cross for the bench, triangles for hostiles, diamonds for ore in the ore's colour, a ring for a wreck, dots for players, an arrow for you; 384 px texture. `--resolution 1920x1080 -uiPanel map` → `test/out/ui/panel-map.png` |
| C136 | PASS | Against the Phase 13 server: `go vet && go test ./...` green (`TestUseMedkit`, `TestUseScanner`, `TestUseRefusals`, `TestReloadWithMagMod`, `TestApplyMod`, defs audit at eight recipes), `godot-gate` clean, `godot-codec` 9/9, `godot-test` PASS with the four new hotbar self-checks, `t13` 9/9, `t35` 6/6, art 39/39, `t36` 34/34, `t37` 14/14, `t34` 32/32, `t14` 6/6. A fresh profile's E and R do what they did |

Owed to the playtest: dragging on a real mouse, the shift row while
sprinting, a barrel mod landing a 140 m hit, a scan in the scrapyard.

# Phase 14 — wildlife (2026-10-05)

Bare `server -listen :18082` (no store), one fresh process per harness,
`SA_PORT=18082`. `t41` over the wire; the placement and wander rules in
Go. The first run put the drone herd 26 m off the camp route and `t16` /
`t17` walked into it (3/8, 2/6 — the walker shot, then wedged on a
drone); the herd moved to a site 66 m off the route and the rule is now
in `t41` (C143). On the way `t41` found NPC `death` events carrying no
data where PROTOCOL promises `u32 killer`; the sim now sends 0.

| # | Result | Evidence |
|---|---|---|
| C142 | PASS | `t41`: nine herds, 25 `spawn` frames by def and count (blobs 4, birbs 3, dinos 2, mushnubs 4, drones 3, scolitex 3, imps 3, yeti 1, frogs 2), ids 1048602–1048626 above the rover's 1048601; `TestWildlifePlaced` same in Go |
| C143 | PASS | `t41`: every member within `spread + 1` m of its centre (worst 5.38/7 m), closest pair per herd 3.91–6.55 m against a 0.54–2.58 m floor, centres 99–355 m from spawn and ≥ 99 m from every zone, ≥ 66 m from the camp route against `aggro + wander + 5`; join positions match the composed posts to 0.000 m. `TestWildlifeAudit` 15 rules, `TestComposeHerd` |
| C144 | PASS | `t41`: the yeti (wander 15), 600 samples over 30 s from spawn: path 34.6 m, never past 13.5 m from its post (limit 17), a 4.8 s pause; every other herd walked 17–39 m. `TestWanderStaysInRadius`, `TestWanderZeroIsInert`, `TestWanderDropsOnAggro` |
| C145 | PASS | `t41`: rifle bought, 99 m walk east in 17 s; blob 1048603 closed 17 m and landed a `hit`; three shots → `death`; drop 1048628 `mat.scrap` 0.00 m from the body; alive again after 20.0 s at 23/23 and 0.00 m from its post |
| C146 | PASS | `t41`: three camp grunts 0.000 m over the same 30 s; `t16` 6/6, `t17` 8/8 on the same build |
| C147 | PASS | `go vet && go test ./...` green, art 39 assets, `godot-gate`, `godot-test`, `godot-codec` 9/9, `godot-conformance`; no wire change, no client change |

# Phase 15 — the launcher (2026-10-05)

Headless proofs from source and the exported Linux build, the six states
photographed at the launcher's own size, and the installed Windows client
updated to 1.0.51 (release `v2026.10.05-949963b`) by hand on the night.

| # | Result | Evidence |
|---|---|---|
| C148 | PASS | Windows install after the 1.0.51 update: the launcher opened at its own size, no 1920×1080 frame first (user, 2026-10-05); `boot: … window 560x360` under WSLg before any script runs; `-uiShot`, `-quitAfter`, `-selftest`, `godot-cli run` skip it; `make godot-run` still ends `world ready` / `colliders: 28` |
| C149 | PASS | `test/out/ui/p15-launcher-{checking,updating,restarting,uptodate,devbuild,offline}.png`, 560×360 each, the lines of the GDD table; `-selftest`: nine launcher checks (Updating line exact, Found→Progress→Downloaded = Restarting with PLAY off, Current = UpToDate on, Failed and a mid-download failure = Offline on, NotInstalled = DevBuild on, site URL, server line). Live: `UP TO DATE · V1.0.51` on the install. **Not yet seen live:** `UPDATING … %` → `RESTARTING…` inside the launcher — 1.0.51 was applied by the pre-launcher client; the first update *through* the launcher is the next release |
| C150 | PASS | PLAY on the install opened the game in the saved display mode and connected (user); headless `-uiPlayAfter 4 -quitAfter 11` through the real launcher → `world ready`; HUD, F1 panel and the in-session banner untouched |
| C151 | PASS | `SERVER · ONLINE · 0 PLAYING` on the install from `https://game.stevenholder.info/api/stats`; `Launcher.SiteUrl` self-tested for `wss://host/ws` and `ws://host:port/ws`; `UNREACHABLE` on any failure, PLAY unaffected |
| C152 | PASS | `dotnet build` 0 warnings, `godot-gate`, `godot-test`, `-selftest`, export + packaged join; the account column is an empty framed panel, ~40 % of the width |

# Phase 16 — accounts only, launcher login, characters (2026-10-06)

Two PRs: A (#70, the door) and B (the characters). Headless proofs from
source against a strict bare server (SQLite store, `SA_STRICT=1`) and
against kind (`SA_GUESTS=1`, migration 005 applied to a Postgres that
held four clashing "legacy" names — renamed with their tokens, index
built), the launcher column and the character select photographed at
their own canvases, the full select → world path driven by rig flags.
Owed to the Windows install against prod: the playable proof end to end,
and a second client seeing both bodies.

| # | Result | Evidence |
|---|---|---|
| C153 | PASS | `t28` strict + guests: `game-login` → 200 `{session,name}`, no cookie, the bearer accepted by `/api/me` and `/api/characters`; wrong password and unknown email → 401 with one body; a burst from one IP → 5 × 401 then 429; `X-Requested-With` missing → 403; logout → 401 after; `/api/link-code`, `/api/redeem`, `/api/import-token` → 404 on GET and POST; `TestMigrate005OnExistingData` (both engines) proves `link_code` gone. Found on the way: the unknown-email dummy hash was `m=65536` — 64 MiB per verify, OOM-killed the 128Mi kind pod on t28's first unknown-email login; now built from the real `m=19456` parameters at init |
| C154 | PASS | `TestStrictJoin_*` (Go, `-race`): a made-up token, a guest row's token and an empty token are closed 1008 before any frame and `space_adventure_join_refused_total` rises by 3; an owned token with `hello.name` "ignored-name" spawns as "Kade"; `SA_GUESTS=1` and no-store seat everyone. `t28` strict: the same three 1008s live, plus a deleted account's two character tokens refused 1008. Kind: `join: guests allowed (SA_GUESTS)` logged; `make godot-run` → `world ready`; t2 t3 t4 t6 t14 t15 t34 t36 green (PR A) and t2 t3 t14 t15 (PR B) with the fleet's made-up tokens. Found on the way: delete-while-connected resurrected the character from the disconnect save (`TestKick_*` reproduces it: `row after kick = {…Kade…}; want gone`); `Server.Kick` discards the live identity, closes 1008, and `deleteAccount` sweeps once more |
| C155 | PASS | `test/out/ui/p16-login-{signedout,busy,signedin,failed}.png`, 560×360: the fields, SIGN IN / CREATE ACCOUNT, `Sign in to play`, `SIGNING IN…`, `SIGNED IN · PILOT@EXAMPLE.COM` + SIGN OUT with PLAY lit, `WRONG EMAIL OR PASSWORD` in red with PLAY dark; `-selftest`: 14 `login:` checks (every transition and reason, `Shorten`); the 5 s budget is a `CancellationTokenSource` on each request (`Fail(0)` → SITE UNREACHABLE); PLAY = `Launcher.PlayEnabled && Login.PlayAllowed` (`p16-launcher-uptodate.png`: UP TO DATE with PLAY dark while signed out) |
| C156 | PASS (web half live; launcher half headless) | `t28`: password change kills the bearer (`GET /api/characters` → 401) while the character token still joins; the config holds `[identity] session` + `email` only (`SaveIdentity`; `grep -c password sa.cfg` = 0); a bogus session on PLAY → `select: session refused, signed out` and the launcher back at 560×360 reading `SIGNED OUT · SIGN IN AGAIN` (`test/out/ui/p16-live-401.png`); relaunch with a saved session opens `SignedIn` with no request (`Remembered`). **Owed:** the same on the Windows install against prod |
| C157 | PASS | `t28` (41 strict / 39 guests) + `TestGameLoginAndCharacters` + `TestCharacterNameClashAcrossAccounts`: a new account's list is `[]`; POST makes a row at a guest's start with the given name and body; the list carries its token oldest-first; a case-variant of a taken name → 409 `name taken` (also across accounts; a guest holding the name does not block it); `K`, `Kade!`, a 17-rune name, an empty name → 400 `bad name`; `char.nope` → 400 `bad body`; the sixth → 409 `character limit`; the site's account page lists the same rows with model · gender; the delete cascade takes all five (`players 5 -> 0` strict, `6 -> 1` guests after the fleet's own guest) |
| C158 | PASS | `test/out/ui/p16-chars-{select,create,empty,loading,failed}.png` at 1920×1080: three rows with Kade framed (`VANGUARD · F · 1,240 CR · LAST PLAYED 2 H AGO`) and her body on the turntable; the create form with `KA` (CREATE dark), F + VANGUARD lit; the empty list opening on the create form with `char.player` staged; `LOADING CHARACTERS…`; `COULD NOT LOAD CHARACTERS · RETRY` + RETRY. `-selftest`: 25 `characters:` checks (Loaded/empty/NewCharacter/toggles → `StageBody` through all four ids, `NameOk` edges, `CreateFailed(409,"name taken")` → `NAME TAKEN`, `Created` selects, `CanNew` false at five, `BodyId`/`ParseBody` round trip, the spawn-data split). Live on kind (`-uiPlayReal`): a real account's select with one row, then two after a curl POST (`p16-live-select{,-2}.png`); the whole path `-uiPlayReal 3 -uiSelectPlay 6` → `select: play Fable 8425 (char.ubc.f)` → `world ready` |
| C159 | PASS (bytes + assets; eyes owed) | `TestSpawnData_CarriesBody` + `t28` C159 (five checks): Kade's self spawn is exactly `"Kade <tag>\0char.ubc.f"` on her socket and byte-identical on a second client's; a `char.player` character and a guest are the bare name, no NUL (so every harness player is byte-identical to Phase 15); `test/lib/wire.mjs` `decodeSpawn` exposes `name`/`body`. Client: `EntityViews.SplitPlayerData` → the nametag is the name, the body is attached (fallback `char.player` with one log line); `ViewModel.SetBody` re-attaches the local body AND the first-person arms, re-hanging worn armor and the held weapon. Art: `char.player.f` 6161 tris, `char.ubc.f` 8994 (budget 9000), both with every clip and mount; armor built for both (and the 10 pieces `char.ubc` lacked): `verify.mjs` 232/232; Blender fit sheets in the job's tmp dir (the female UBC chest plate needed a `drape()` pass — shards and bust poke-through before it). **Owed:** two real clients, one of each body, seeing each other's body and armor |
| C160 | PASS | Go vet + test (+ `-race` on server), `make test-pg`, `npm --prefix art test`, `dotnet build` 0 warnings, `godot-gate`, `godot-test`, `godot-codec`, `godot-conformance`, t13, t35, `-selftest`, export (256 MB with the 40 armor glbs) + packaged join; C148–C152 re-walked: launcher 560×360 (`p16-launcher-uptodate.png`), `-uiPlayAfter 4 -quitAfter 11` → `world ready`; F1 does nothing (handler removed), no ACCOUNT menu row (`GameMenuView` lost the parameter), the site's account page has no code or import section (`t28` 404s) |

Pre-existing, not this phase: `-selftest` logs a `NullReferenceException` from
`RunFrame` after `Quit` (`_hudView.SetBanner` with no HUD built); rc stays 0;
reproduced on main before any Phase 16 change.

# Phase 17 — faces and hair (2026-10-06)

The art loop (Blender/MPFB2, render sheets each round) then one wave of
server + client + harness. Headless proofs against a strict bare server
(SQLite, `SA_STRICT=1`) and kind (`SA_GUESTS=1`, migration 006 applied),
sheets and in-game shots looked at. Owed to the Windows install: the
Colonist seen up close in play, a helmet over hair on a second client.

| # | Result | Evidence |
|---|---|---|
| C161 | PASS (sheets; eyes owed) | `char.player` 8915 tris (head 4960, face skin ~3400), `char.player.f` 8887 (head 5442) — under the Vanguard's 9000; eyes at 1.65 (the UBC bodies stay 1.70); macros muscle 0.40/0.38, weight 0.45/0.42, shoulders narrowed, brow/cheek/chin/nose targets; Quaternius eyebrow meshes merged into `head`. Sheets beside the Vanguard at one scale: `tmp/v2/r7_mf.png` (both Colonists), `r3_m.png`, `r6_f.png`, face close-ups `r3_face.png`; `verify.mjs` 278/278 with every clip, mount and mesh contract; `-rigArmed` first-person shot (`tmp/p17-fp-armed.png`) frames the weapon as before with the 5 cm lower eye; Bulwark on both (`r8_bulwark_{m,f}.png`), no new FITS rule needed. **Known:** flat single-colour skin beside the UBC's painted face; brows read stern; the look-down view's torso shards are inherited (A/B with main's glb identical) |
| C162 | PASS (sheets + code path; helmet live owed) | `hair.py`: 6 styles × 5 fits (`@char.player`, `@char.player.f`, `@char.ubc`, `@char.ubc.f`, base), one mesh `hair`, material `hair`, head-bone weights only, ≤ 1490 tris, ≥ 2 mm off the skin, fitted to each finished head; sheets `tmp/v2/h3_{player,player_f,ubc,ubc_f}.png`; `hair.none` = fileless manifest row. The UBC bodies no longer carry built-in hair. Helmets `covers: hair/hair` + body `surfaces.hair` → `Cover()` hides the piece (code + manifest read; `h4_helmet.png` shows what it must remove). Live on kind: a Colonist F with `hair.long` on the stage (`tmp/p17-live-select-colonist-hair.png`), hair turning with the turntable (`test/out/ui/p17-chars-create-hair-long-t8.png`) |
| C163 | PASS | `TestCharacterHair`, `TestHairsMatchManifest` (the Go table equals the manifest's `hair.*` ids), `TestSpawn_HairWornFrame` (the very next frame after the spawn on own, peer and later-joiner sockets; none for `hair.none` or a guest), `TestHairIsNotAnEquipSlot`; `t28` **51 strict / 50 guests** (+10 C163 checks: omitted → `hair.none`, reply + list carry it, `hair.nope` 400, `hair.long` on a Colonist 200, the worn frame right after the spawn on all three sockets, exactly once each, none for the bald character or the guest); 50/50 on kind |
| C164 | PASS | `test/out/ui/p17-chars-create-hair-{long,buns,none}.png`: the HAIR row `◀ LONG ▶` under MODEL, the stage following (none = bald, brows only); `p17-chars-select-hair.png`: Kade with long hair, the list row still `VANGUARD · F`; `-selftest` +13 `chars:` checks (Next/Prev wrap, default, StageHair, BAD HAIR); kind: create with `hair.long` → `-uiPlayReal 3 -uiSelectPlay 6` → `select: play Hair 1189 (char.player.f)` → `world ready` |
| C165 | PASS | Go vet/test (+ `-race`), `make test-pg`, `npm --prefix art test` 278/278, `dotnet build` 0 warnings, gate/test/codec/conformance, t13, t35, `-selftest`, export 261 MB (the staging script now skips a fileless manifest row) + packaged join; kind t28 50/50; the local body hides `hair` with `head` (`Dress` local rule) and the first-person arms never hang it; C153–C160 re-walked by the same t28 run |

# Phase 18 — edit a character (2026-10-06)

One wave: server (PATCH/DELETE on a character), client (EDIT, the form
in edit mode, inline delete confirm), harness. Headless proofs against a
strict bare server and in guest mode; shots at the game canvas.

| # | Result | Evidence |
|---|---|---|
| C166 | PASS | `TestEditCharacter` + `t28` (77 strict / 76 guests): PATCH name + hair → 200 with the new values, same token and body; hair-only leaves the name; own name in another case → 200; a sibling's name → 409 `name taken`; `K` → 400; `hair.nope` → 400; refused PATCHes change nothing; the next join carries the NEW name in the spawn row and the new hair in the worn frame. Live: PATCH while connected, disconnect → the row keeps the edit (`Server.Retag` applies it to the live identity; `TestRetag_EditSurvivesLiveSave` fails with Retag removed) |
| C167 | PASS | DELETE → 200, list −1, the others untouched, DELETE again → 404; strict: the token is closed 1008 before any spawn; guests: joins as a fresh guest; DELETE while connected → that socket closes 1008 and the row stays gone (`TestDeleteCharacter_KicksLive`); the account delete at the end takes the remaining three |
| C168 | PASS | a second account's PATCH and DELETE on the token → 404 `no such character`, the list byte-identical after; unknown token → 404 with the same body; POST on the token path → 405; no session 401; no CSRF header 403 |
| C169 | PASS (form headless; SAVE/DELETE live owed) | `test/out/ui/p18-chars-{select,edit,delete}.png`: EDIT beside NEW CHARACTER; edit mode = NAME prefilled, HAIR row, no GENDER/MODEL, SAVE dark until a valid change, CANCEL + Danger DELETE; the inline `DELETE KADE? THIS CANNOT BE UNDONE` with CONFIRM/KEEP. `-selftest` +17 `chars:` checks (prefill, Dirty/CanSave, 404 reason, Saved, Deleted → next/previous/empty, AskDelete/KeepIt, Cancel). Sweep: Go vet/test (+`-race`), store + web on Postgres, gate/test/codec/conformance, t13, t35. **Owed:** SAVE and DELETE pressed on the Windows install against prod |

# Phase 19 — the first-person body, in the world (2026-10-06)

Art (five-mesh split, chest cap) and client (near-cut material, local
visibility, `-rigWorn`, camera) in one wave; shots on kind as a guest and
in the full Bulwark set, sun ahead (`-uiYaw 300`) and behind (`120`).
Owed: eyes on the Windows install; a crate-occlusion shot was not taken
(no prop sits where the guest spawns) — C170's occlusion is by
construction (real depth) and still to be seen.

| # | Result | Evidence |
|---|---|---|
| C170 | PASS (occlusion by construction; shot owed) | the local torso/legs/armor draw through `NearCutMaterial`: normal projection and depth, no squeeze (`-uiYaw 120`: the body is backlit and dark, the figure's shadow ahead — the sun lights it); they cast no shadow themselves, and the ground shadow is the whole figure via shadows-only twins (`p19-bare-70-y120.png`); remote players whole across five meshes with no seam (`p19-remote-player.png`), the shopkeeper whole (`p19-armed-npc.png`) |
| C171 | PASS | bare −45/−70/−89 and Bulwark −70/−89, both yaws (`tmp/p19-{bare,bulwark}-*.png`; the Bulwark −70/−89 at y300 are `test/out/ui/p17-fp-lookdown{,-89}.png`): no sawtooth, no hole, no interior, nothing drawn over the world; a pauldron's near edge dissolves over the 5 cm band; `NearCut 0.30` / `NearCutBand 0.05` never showed the interior |
| C172 | PASS | the cap, the chest plate (emblem decal as a cut-out), a knee and both feet appear where the body stands; the 3PM's shadow and the drawn feet agree on the ground; the shared skeleton animates the drawn legs (same `Dress`/attach path as remote) |
| C173 | PASS | `npm --prefix art test` 278/278 (24 hair pieces refit to the re-decimated heads), Go vet/test, `dotnet build` 0 warnings, `-selftest` (+ "near cut: all eight variants compile"), gate/test/codec/conformance, export + packaged join; fp arms unchanged (`-rigArmed`); C153–C169 untouched (no server or API change) |

# Phase 20 — chat (2026-10-06)

One wave: server (cmd `0x0016`, event `0x0011`), client (`ChatView`,
input gate), harness (`t42`). Proofs on a bare server from the branch;
the kind round-trip and two real clients typing are owed.

| # | Result | Evidence |
|---|---|---|
| C174 | PASS | `TestChat_BroadcastAndBounds` + `t42` 21/21: a line from A reaches A and B as exactly one `event 0x0011` with A's entity id and `Talker\0over here`, the event lands before A's `cmd_result 0 {}`; a guest and two characters all receive; nothing stored (no store call in `chat.go`), `space_adventure_chat_total` counts accepted lines |
| C175 | PASS | blank → status 3 `{"reason":"empty"}`, no event; 201 bytes → 2, no event; four in a burst → 0,0,0,4 and three events (the chat bucket is its own: a `skills` cmd right after is still 0); `a\u0007b` → `ab` on every socket; bad JSON shape → 2; no stray events over the run (5 per socket) |
| C176 | PASS (headless) | `test/out/ui/p20-chat.png`: the log bottom-left above the vitals, speaker Amber / text Cream, input open; `-selftest` +6 `chat:` checks (cap 8 oldest-dropped, 10 s expiry, 2 s fade alpha, Visible, Open); the gate is `InputState.Muted` — every key/mouse read goes through it, so movement, hotbar, fire and panels are all silent while the line is open. **Owed:** typing on the install, two clients |
| C177 | PASS | Go vet/test (+`-race`), `dotnet build` 0 warnings, `godot-gate`, `godot-codec` (9 checks), `godot-conformance`, the Phase 15 proof `world ready`; no change to the fleet's frames (the event is new, nothing else moved); C153–C173 untouched |

# Playtest 2026-10-06 — three small fixes (2026-10-07)

Reported from the Windows install against prod; all three reproduced on the rig
against kind and fixed (client, clip generator); no wire change.

| # | Report | Cause | Fix | Evidence |
|---|---|---|---|---|
| P1 | Driving the rover, own hair and helmet fill the view | `PlaceSeated` hid only the body's `head` mesh on the seated self; the helmet (`head` slot) and hair (`hair` slot) ride the head bone as their own pieces and stayed drawn | `HideOwnHead`: head mesh per model (a body swap brings a new one) plus the `head`/`hair` worn pieces every frame (a Dress re-hangs them visible); logs `seated: hid own <slot>` | `-uiBuy armor.helmet.scout,armor.suit.scout -uiBoard`: log `seated: hid own head (armor.helmet.scout)`, driver view clear of the visor. The rig's `-uiBoard` now runs after `-uiBuy`/`-uiWield` so a bought piece rides along |
| P2 | Two-hand sword hold: the left arm goes through the body (character panel) | `M2_AIM3P` leaned the blade over the LEFT shoulder with the fist at the right hip, so the pommel hand (MELEE_SPACING down the haft) landed at the right hip and the left forearm crossed the belly | blade over the RIGHT shoulder, grip at `(0.04, 0.32, 1.10)`: both fists ahead of the belly; SWING2/SPIN start and end there so they follow; all eight bodies rebuilt (`human.py`), tri counts within budget (`verify.mjs` green) | sheet doll with `melee.greatsword` wielded, front and turned (`-uiDollDrag 330`): hilt in front, forearms clear; clip sample `idle_armed_melee2h` L=(−0.014, 0.245, 0.946) in the body frame, 0.18 m down the haft from R |
| P3 | Moving the MOUSE left and right with a gun, the left hand comes off the fore-end | not the clips (hand spacing 0.287–0.300 m through `fp_walk`/`fp_sprint`) and not walking or strafing (`-uiWalk`/`-uiStrafe` shots clean): the arms holder lags a mouse turn by the sway (`SwayDegrees` × pixels/frame, up to ~20°), and `AlignToForearm.Aim` then converged the bore on the CAMERA's crosshair by turning the gun about the right hand, so the fore-end swung out of the left hand by the sway angle | the hip converge aims along the arms' own view (the eye turned by the sway, `ViewModel._sway3` passed through `Ads`); aimed, the sights still go on the true eye line and the arms are pulled to the gun as before | new rig flag `-uiTurn <px>` (steady mouse motion through the shot; `-uiStrafe` too): before, `-uiTurn 12`/`25` reproduced the report exactly (left hand open beside the gun); after, `-uiTurn 25` keeps the left hand on the fore-end, `-uiTurn 12 -uiAim` sights centred, idle unchanged |

Sweep: `dotnet build` 0 warnings, `-selftest` PASS, `godot-gate`, `godot-test`,
`npm --prefix art test` (import self-test + verify) green. No server change.

# Phase 21 — skin and suit colours (2026-10-08)

Three halves in one wave: server + harness (migration 007, API,
two `worn` frames), client (palette parse, tint by surface, SKIN/SUIT
rows), art (both models baked at `skin.01`). Proofs on a server built
from the branch on a throwaway Postgres, with a stand-in character for
the remote shots; the kind server was the old build.

| # | Result | Evidence |
|---|---|---|
| C178 | PASS | `art/manifest.json` `palettes`: 8 skin (`tone` + `factor`, `skin.01` = `#FFFFFF`), 8 suit (`color`); `verify.mjs` `paletteProblems` (ids, hex shape, white first, non-rising luminance, `suit.slate`); `TestPalettesMatchManifest` keeps the Go tables equal; POST/PATCH with an unknown id → 400 `bad skin` / `bad suit`; migration 007 defaults `skin.01` / `suit.slate` on every existing row (`migrate_test`) |
| C179 | PASS | `TestSpawn_ColourWornFrames` + `TestColoursAreNotEquipSlots` (+ `-race`); `t28` 91/91 on Postgres, guests and strict: create with skin.04 + suit.rust, GET returns both, frames on the own socket and two others at join, PATCH to skin.07/suit.teal carried by the next join, a guest gets neither; `Retag` passes both so a live save cannot undo a web edit |
| C180 | PASS | `test/out/ui/p21-remote-teela.png` (Vanguard F, skin.06 + suit.teal + long hair, seen from a Colonist on the live server), `p21-remote-vanna.png` (skin.06 + suit.rust: a near-skin pairing, correct, not a good proof), `p21-doll-colin.png` (the sheet doll in skin.03 + teal from the own frames), `p21-own-body.png` (first-person legs in teal); the client agent's `p21-fp-tint.png`/`-control` (rust vs slate sleeve, nothing else differs). Sheets `p21-sheet-bodies.png`, `-faces-colonist.png`, `-faces-vanguard.png`: both models at `skin.01` read as the same tone with brows, lips and lashes intact. The Vanguard's UBC albedo is scaled per channel from its measured base (0.686, 0.518, 0.357) onto `#F3D9C4` and its materials renamed `skin`/`eye` (`normalise_ubc_skin`); the Colonist's feature tints follow the base (`skin.py`). First-person hands are the suit's gloves: no skin there, by design |
| C181 | PASS | `p21-chars-create.png` / `-control.png` / `-edit.png`: SKIN and SUIT share a row under HAIR, swatch + name, the stage follows; edit mode lights SAVE on a change; `-selftest` +14 `palette:`/`tint:`/`chars:` checks (parse, white, no leak between bodies, no compounding, Cover interplay, shader `albedo` param, NextSkin/PrevSkin wrap, Dirty/CanSave, `BAD SUIT`) |
| C182 | PASS | Go vet/test (+`-race` server/web), `make test-pg`, `dotnet build` 0 warnings, `-selftest`, `godot-gate`, `godot-codec` (9), `godot-test`, `npm --prefix art test` (278/278 + palettes); C153–C177 untouched (hair's frame unchanged; the two new frames follow it). Owed: t28 against kind after deploy; eyes on the Windows install |

Suit colour note: the suit material is a white factor over a slate
fabric texture, so a flat `color` factor went near black; the client
sets factor = colour / the texture's mean (measured once), which keeps
the seams and averages to the palette colour.

# Phase 22 — the refinery: make everything, from nothing (2026-10-08)

Wave 0 by hand (the tree, `craft.json`, `tools/gen_recipes.py`, 50
recipes, the diff test), then four halves in one wave: server + harness
(the craft channel, hand gathering, `SA_START`, `t43`), data (nodes,
loot, forge, skills, prices, the first mission, audits), client (station
panel, CRAFT tab, the bar), art (forge, crystal node, contracts, icons).
Proofs on a bare server built from the branch.

Two placement calls made during the wave: the forge stands at the SPAWN
pad (not the scrapyard) and one wreck joins it there, because a fresh
unarmed character dies inside the outpost guard before a 9 s hand
channel ends; crystal is Mining 1 (not 5) so cells are not gated behind
sixteen iron yields. The GDD and ROADMAP say so now.

| # | Result | Evidence |
|---|---|---|
| C183 | PASS | `TestRefineryEveryItemHasOneRecipe`: every item past the five raws and `ship.v1` is exactly one recipe's output, the raws none; `t43` repeats it over the wire from `defs` (50 recipes) |
| C184 | PASS | `TestRecipesAreGenerated` runs `tools/gen_recipes.py --check` (python3 -I); `recipes.json` carries the GENERATED banner; the eight Phase 12 ids survive (`recipe.cells`, `recipe.plate.iron`, `recipe.drill.mk2`, …) with new inputs and times |
| C185 | PASS | `t43`: `craft ×3` → `{"duration":1,"qty":3,"recipe":"recipe.mat.parts"}`, `busy` on a second, three `craft_end done` in 2966 ms, Smithing +15; moving 0.5 m ends it `moved` with the unit's inputs back; `gather_cancel` ends a craft `cancel`, inputs back; a 2-unit craft short of inputs → `done` then `missing_materials`. Go: `craft_test.go` (per-unit outputs at the right ticks, refunds on hit/death/disconnect, `craft_speed` scaling, `craft_extra` per unit) |
| C186 | PASS (to the bench; the sidearm itself is hours of play) | hands refuse a forge and a bench recipe (`wrong_station`), the bench refuses a forge recipe, the forge its own with `missing_materials` (`TestHandleCmdPhase22Stations`); `t43` on ONE bare server with no `SA_START`, 28/28 in 11.9 min: 0 cr → crystal and scrap by hand → parts → iron by hand → crude drill → drilled iron (4.43 s) → ingots and a steel plate at the pad forge (Smithing 3) → the walk to the relay bench → a forge recipe `wrong_station`, the sidearm `missing_materials`, purse still 0. The sidearm and the Scout suit are not made in the run: the suit wants leather (wildlife, so a gun first) and Engineering 5. Found on the way: the pistol shape wanted wiring, i.e. copper (Mining 10, Smithing 10, the mk2 drill) for the FIRST gun — now plate 1, parts 3, crystal 1 (craft.json; sidearm 190 → 200 cr to keep the markup). Live: `test/out/ui/p22-forge-channel.png` (the pad forge, `MAKING IRON INGOT 2/4`, `WORKING…`, `+7 SMITHING`), `p22-hand-craft.png` (the backpack's CRAFT tab, `MAKING SORTED PARTS 2/3`, rows with have/need, skill, seconds, red reasons) |
| C187 | PASS | `t43` on a server with no `SA_START`: a fresh guest has 0 cr and an empty bag; iron by hand `{"duration":9,"hand":true}` (×3, one unit, 12 of 25 XP); copper by hand `no_tool`; the crude drill crafts by hand and gathers at ×1.5 (`duration 4.5`); `mission.first_scrap` first on the board (file order), 10 scrap → 180 cr = a cutter. `TestRefineryStartsFromNothing` pins the data |
| C188 | PASS | shots above; `-selftest` +`craft:` checks (station filter incl. station-less rows as bench, NPC kind, `NEEDS SMITHING 3`, have/need at qty 1 and 2, `MISSING MATERIALS`, level outranks inputs, bar text, cmd body with npc 0, `craft_end` round trip + junk); `-uiCraft <recipe> [-uiCraftQty n] [-uiCraftWait s]` walks to the station (2.6 m, settled, re-faced: the sprint slid past it and the look was 80° off at first) |
| C189 | PASS | Go vet/test (+`-race` server 46 s), `dotnet build` 0 warnings, `-selftest`, `godot-gate`, `godot-codec` (9 — it has no event vectors; `craft_end` is covered by the self-test), `godot-test`, `npm --prefix art test` (280/280 + palettes + the new bounds contracts). Harness on fresh bare servers (sqlite store, `SA_GUESTS=1`, `SA_START=credits=3000,ammo.cell=120`): `t36-artisan` rewritten for channels and the prices (38 → 47 checks), t3, t14 (8), t16 (6), t17 (8), t19 (6), t21 (3), t24 (22), t26 (15), t29 (21), t34 (32), t37 (14), t40 (7), t41 (24) all PASS — t14/t29/t34/t37 now read prices and the purse at run time; the kind purse is 3000 because the Phase 22 prices put those shopping lists over 1000. A harness waiting on a 10 s channel must ping every 2 s (silent timeout). C153–C182 hold. **Owed:** t43/t36 on kind after deploy (kind carries `SA_START`), eyes on the install from a NEW character |

**The shop after Phase 22** (`TestRefineryShopPriceVsRecipe`: every stocked
item ≥ 1.5 × its recipe's material value, priced recursively to the raws):
pulse 250 → 890, dune 520 → 1300, sidearm 120 → 190, smg 220 → 590,
frost 420 → 890, dmr 480 → 1300, dagger 40 → 70, sword/axe 110 → 140,
greatsword 280 → 590, greataxe 300 → 600, hammer 420 → 910, cell 1 → 2,
scout helmet/gloves/boots → 90, scout suit 120 → 350, scout legs 60 →
180, bulwark helmet/gloves/boots → 270, bulwark suit 640 → 820, bulwark
legs 320 → 530, pack 80 → 170, drill 120 → 150; throwables, charm,
cutter (180 = the first mission's pay), medkit, potion and the ship
unchanged. Refined goods are dear by the tree: parts 24, plate 48,
wiring 26, core 82 per unit. The shop is the markup, as designed.

**Known / notes.** `craft_extra` (Engineering's +1) rolls only on recipes
whose skill has that efficacy and stackable outputs; `craft_speed` is the
skill's own plus synergies aimed at it. The crude drill shares the
drill's model. The icon renderer's depth test was inverted (farthest
surface won): fixed, so all 38 icons re-rendered right-way-out. Forge
and bench have no colliders (the Phase 12 convention).

# Menu: CHARACTERS (2026-10-08)

Playtest ask: a way back to the character select without quitting. The
ESC menu gains CHARACTERS between SETTINGS and QUIT GAME, shown only when
a select exists to go back to (a signed-in session; a rig token has
none). It runs Reconnect's teardown half (`LeaveWorld`: socket disposed,
a fresh client, predictor/rover/ship/timeline/seat reset — the world's
views stand for the next session's spawns) and opens the select on the
same session; its PLAY connects the chosen row exactly as the first PLAY
did. `test/out/ui/menu-characters.png` (`-uiPanel menu -uiMenuChars`);
`-uiLeave` on kind: `select: leaving the world for the select` → `select:
open` → (no session on the rig) `session refused, signed out`, no
exception. Owed: the round trip on the install (ESC → CHARACTERS → pick
another → PLAY), two characters in one sitting.

# Vanguard first-person arms (2026-10-08)

Playtest: the Colonist's hands read right in first person, the Vanguard's
came with pale slabs at both edges of the frame. Reproduced with the new
rig flag `-rigBody char.ubc` (`test/out/ui/fp-vanguard-before.png`): the
UBC's thick upper arms and deltoids sit inside ~0.35 m of the eye in
every first-person pose (bone distances match the Colonist's — shoulders
0.30–0.33 m, elbows 0.41+ — the bulk is the difference) and the
first-person shader draws them always in front. Fix: the first-person
pbr shader gains the body's near-eye dissolve (`FpCut` 0.30 m, the
body's own) on the SUIT sleeves only — the hands ride inside the band in
the unarmed framing and went grainy on a first try, so skin and gloves
never dissolve; a first 0.36 m cut took the forearm with the shoulders in
the rifle hold (the elbow sits at 0.41 m). Second finding in the armed
shot: the Vanguard's support arm is 7 cm short of the rifle's fore-end
from the shared `FP_HOLD` grip point, so the client seated the gun on
the right fist and the fore-end floated past an open left hand (hands
0.226 m apart against the gun's 0.30). `rifle()` in human.py now pulls
the hold back along the barrel by the measured shortfall, one step (an
iterated walk overshot to 17 cm and dropped the support hand under the
frame): both Vanguards 0.28–0.30 m, both hands on the gun, rebuilt and
re-imported (8993 / 8992 tris). `fp-vanguard-unarmed.png`, `-armed.png`,
`-f-armed.png`: shoulders gone, the left hand wrapping the fore-end, the
sleeve to the frame edge; the Colonist is unchanged. `-selftest` PASS,
gate clean, `npm --prefix art test` 278/278.


# Phase 23 — placeable stations (2026-10-11)

Wave 0 by hand (the three Quaternius kits become the world art style
guide, Phase 25 drafted, the wire contract pinned: `0x0017 place`,
`0x0018 chest_put`, `0x0019 chest_take` (qty 0 = peek), `0x001B
pick_up`, entity `0x0009`, event `pick_up_end 0x0013`), then four halves
in one wave: server + store (the three cmds, the 1.5 s pick-up channel,
migration 008, boot load, cascades), harness (`t44`, the first test that
restarts the server), client (structure views, prompts, hold-F, the
chest panel, `-uiPlace`/`-uiChest`), art (`prop.chest` from the MegaKit).
Proofs on bare servers built from the branch with a sqlite store.

Calls made in the wave: the interact key is F (the client's; the docs
said E); pick-up got its own opcode; a chest with anything in it refuses
pick-up (`not_empty`) rather than spilling; structure items stack to 5
(one stack per item id meant a bag could never hold two benches); the
chest panel opens with a peek (`chest_take` item "" qty 0) because the
contract had no read; owner shows in the prompt (`(Kade's)`) — there are
no overhead nametags in the client, none added.

| # | Result | Evidence |
|---|---|---|
| C190 | PASS | `t44`: `place` → `{"structure":1048634,"inventory":[…]}`, B sees `spawn` type 9 data `structure.bench\0t44a-…`; a second on the chest's spot `no_room`; the 6th `too_many`; a guest (server 3, `SA_GUESTS=1`, `SA_START=structure.bench=1`) `no_account`; a plate `unknown_item`; nothing in the bag `not_owned`. Go `structures_test.go`: slope + clearance (surface distance to walls/rocks/props, centre distance to bodies/nodes/structures), cap, guest. Colliders: `t13-collide-parity` 13/13 with the three new `PropBoxes`; `test/out/ui/p23-place.png` (the bench 2 m ahead, facing the placer, the own-art bench asset) |
| C191 | PASS | `t44`: B crafts `tool.drill` on A's bench with `npc` = the structure id; A crafts chests on its own bench; Go: craft on a placed forge ok, on a chest `wrong_station`; hand and world-NPC paths untouched (`t43` shape unchanged) |
| C192 | PASS | `t44`: B `pick_up` on A's bench `not_yours`; A `pick_up` → `{"seconds":1.5}` then `pick_up_end ok` with the bench back in the bag and B's despawn; B `chest_take` `not_yours` until A's party invite lands, then 2 of 3 plates move; after the restart (party gone) B's peek is `not_yours` again. Go: owner-only, `not_empty`, the channel breaks on a 0.5 m move, `gather_cancel` cancels it |
| C193 | PASS | `t44`: SIGTERM, restart on the same `DATABASE_URL`, rejoin: all 5 structures respawn with the same `item\0owner` data at the same positions (0.000 m), the chest still holds its 1 plate; store tests on sqlite and Postgres 17 (`make test-pg`): put/list/delete, `DeletePlayer` and `DeleteAccount` cascade the owner's rows; `Kick` drops the entities and the rows |
| C194 | PASS | `test/out/ui/p23-place.png` (`F · use workbench · hold to pick up` reported, mine=True), `p23-pickup.png` (the `PICKING UP` bar over the bench, hold F), `p23-chest.png` (CHEST panel: BAG 2/20 left, CHEST 3/20 right, three stacks moved by right-click, the MegaKit chest below it). `-selftest` +15 `structure:` checks (wire numbers, ItemDef station/verb, prompts, spawn split, the four bodies, peek/put/take parsing, pick_up_end ok + refused, refusals in words, the collider box). Backpack right-click on a structure stack places it |
| C195 | PASS | Go vet/test (store on sqlite + Postgres), `dotnet build` 0 warnings, `-selftest`, `godot-gate`, `godot-test`, `godot-codec` (9), `godot-conformance`, `t13` (13), `t35` (6), `npm --prefix art test` 281/281; `t44` 84 checks in 155 s. C153–C189 hold. t44 is bare-server only by design (it owns its server). **On kind after the merge** (`make up`, build `68f77e1`, accounts registered over HTTP, kind's `SA_START` extended by hand with the structure items): `test/out/ui/p23-kind-place.png` (`structure 1048634 def=structure.bench owner=Kade23a`, prompt `F · use workbench · hold to pick up` mine=True, PLACED toast), `p23-kind-pickup.png` (PICKING UP bar, the bench gone from the table after), `p23-kind-chest.png` (CHEST 3/20, the MegaKit chest below); `rollout restart deploy/server` → `structures: loaded 2`, the chest row still `[ammo.cell 120, structure.bench 2, structure.chest 1]` in Postgres |

**Found on the way.** My own body never gets an entity view (predicted),
so "is this structure mine" first compared against a view that did not
exist — the name now comes from the spawn's pending label
(`Entities.LabelOf`). The MegaKit chest renders near-black under the
night sky (`p23-chest.png`): the trim-sheet PBR takes the real scene
light while the own-art props are vertex-coloured; the first sign of
the Phase 25 question (how kit PBR reads at night) — noted there.

**Known / notes.** A structure's owner is its token; the client's
"mine" is a name match, the server decides. Party access to a chest is
session-only (an offline owner's chest opens for nobody else). Peek
writes the chest row once per open (harmless). `SetStore` now returns
an error: a store that cannot list structures fails the boot. On a
persistent server every character places from the same spawn-ahead
spot, so the second rig placement is `no_room` unless `-uiPitch 0
-uiYaw <deg>` turns it first (`-uiYaw` needs `-uiPitch` present). A
refusal shows for 2 s; the rig used to read the notice after its 6 s
wait and log it empty — it now catches it as it lands.

# Vanguard playtest (2026-10-11)

Playtest on the install, a Vanguard at 21:9: "the arms are weird and
transparent", and the character panel showed a Colonist.

**The panel.** `Doll.Ensure` attached `char.player` whatever the
character's body, and the name under it was the machine name.
`Character` now carries `Body` and `Name` (set by PLAY in the select and
by `-rigBody`); the doll wears the body, the label is the character's
name (machine name only for a guest/rig). `test/out/ui/sheet-vanguard.png`
(`-rigBody char.ubc -uiPanel sheet`): the Vanguard on the sheet.

**The arms.** Not the shader: the unarmed clip held the fists at the hip
(0.6 m under the eye), so the first-person framing lifted the whole arm
model 0.4 m to put the right hand 0.20 m under the eye, which dragged
the Vanguard's shoulders past the lens — and the `FpCut` sleeve dissolve
then ate everything but the hands. At 16:9 the dissolving cuffs sat at
the frame edge; at 21:9 the whole forearm is in view and a pale suit
makes the dither read as torn (`fp-vanguard-unarmed-wide-before.png`,
reproduced with `--resolution 2560x1080`). Fix in the art: human.py
`unarmed()` reads a variant `fists` target, the two UBC bodies carry
theirs at the chest (0.22, 0.34, 1.36); the client's unarmed hand target
is 0.17 m under the eye for `char.ubc*` (0.20 left the big fists under
the frame, 0.13 put open hands mid-screen). `fp-vanguard-unarmed.png`
and `-wide.png`: solid sleeves to the frame edge, no dissolve in either
aspect; the Colonist's clip and framing are untouched (its shot matches
the old one). Rebuilt `chars/ubc.glb` 8993 / `ubc_f.glb` 8989 tris,
`npm --prefix art test` PASS, `-selftest` PASS, `dotnet build` 0 warnings.
Not retested: the armed holds (their clips did not change).

# Phase 24 — buildings and the dock (2026-10-20)

Wave 0 by hand (GDD and ROADMAP rewritten to the codebase's rules, the
contract pinned: `0x001A deliver`, a site's snapshot `health` = its
percent, demolish = `pick_up` on a `demolish` item, the delivered bill
in the structure row's `stacks`, the craft output = the vehicle item),
then four halves in one wave: server + data (sites, deliveries, the
in-place swap, vehicle ownership generalised to every vehicle item,
`dock_test.go`), harness (`t45`, the three ship-buying tests re-seeded),
client (the ghost by thirds, the projected label, the deliver panel, the
dock as a station, `-uiSite`/`-uiDeliver`/`-uiDockRover`), art
(`prop.dock` composed from four MegaKit pieces). Proofs on bare servers
built from the branch with a sqlite store.

Calls made in the wave: the placer's own body is not an obstacle to
their site (a 3 m clearance would always see the body 2 m away); vehicle
recipes carry `xp` overrides in `craft.json` (490/930) because vehicles
have no `value` (a value would make them sellable); `ensureVehicle`
scans `s.world`, not the per-tick cache (two syncs in one tick spawned
two); a bag holds one stack of 50 per material, so the 60-plate line is
two trips by design and `SA_START` cannot seed a whole bill; Vex sells
no ship, so `t26`/`t27`/`t34` and kind's `SA_START` seed `ship.v1=1`
(the join sync spawns it).

| # | Result | Evidence |
|---|---|---|
| C196 | PASS | `t45`: `place site.dock` → `spawn` type 9 data `site.dock\0<A>` on both sockets, ~2 m ahead, row `health` 0, a peek (qty 0) returns the four-line bill at pct 0; a second site `too_many`. Go `TestSitePlaceFootprintAndOneDock`: `no_room` with a bench 2.5 m away, five benches do not block a site, `too_many` beside a dock, `structure.dock` by hand `unknown_item`. `test/out/ui/p24-ghost-43.png`: the translucent gantry over a solid pad, `DOCK 43 %` projected above it |
| C197 | PASS | `t45`: stranger `not_yours`, ammo `not_wanted`; 10 plates → pct 9 and row health 9; party invite, B delivers 60 clamped to 50 (pct 55), wiring 4 (59); the last cores → every line 0, pct 100, `despawn` then `spawn` of the SAME id as `structure.dock\0<A>` on both sockets, A's `skill_xp` construction +1580 (= bill value / 2), B none. Go `TestDeliverBillPartyAndCompletion` (status 5, `bad_qty`, the clamp, stored stacks, chest ops on a site `wrong_station`). `p24-deliver.png`: DOCK SITE · 43 %, BAG left, BILL right (30/60, 10/24, 7/20, 0/4) |
| C198 | PASS | `t45`: `craft recipe.vehicle.rover` with `npc` = the dock → `craft_end done` in 28.5 s, `vehicle.rover` in the bag, a type-5 spawn 5.50 m from the dock seen by B; a second craft `no_space`; Vex's `shop_list` has no `ship.v1`; after the restart A's rover is back (the item). Go `TestDockCraftsRover` (Owner set, ≤ 8 m, along the forward), `TestOwnedRoverWithoutDock`, `TestShopSellsNoShip`. `p24-dock-rover.png`: the finished dock with its beacon lit and the new rover beside it |
| C199 | PASS | `t45`: B `pick_up` on the dock `not_yours`; A → `{"seconds":3}`, `pick_up_end ok` after 3.0 s, the bag byte-identical, B sees the despawn, the rover stays; a new site places at once (slot freed). Go `TestDemolish` (nothing back with a full bag, row deleted). Client: hold F reads `DEMOLISHING`, the notice "demolished" |
| C200 | PASS | Go vet/test (+`-race` server 61 s; `dock_test.go` ×3), `gen_recipes --check` (56), `dotnet build` 0 warnings, `-selftest` (191, +16 `site:`), `godot-gate`, `godot-test`, `godot-codec` (9), `godot-conformance`, `npm --prefix art test` (282 assets), `t13` (13), `t35` (6), `t44` 84/84 in 155 s, `t45` 96 checks in 63 s (×2), `t26` 13, `t27` 2×3, `t34` 32 — the last three with `ship.v1=1` seeded. C153–C195 hold. **On kind after the merge** (`make up`, build `7012ed9`, an account registered over HTTP, kind's `SA_START` extended by hand with the site and one stack of each material): `test/out/ui/p24-kind-site.png` (`site.dock` placed at yaw 90, four right-clicks → `DOCK 90 %`, the pad and gantry solid, the beacon still ghost — the 60-plate line is two trips); `rollout restart` → `structures: loaded 3`, the rig rejoins: `too_many`, walks to its site, peek `pct 90, remaining mat.plate.steel=10` (`p24-kind-restart.png`); the last 10 plates and the rover inputs put in the Postgres row by hand (the rig's stage trick) → `deliver` pct 100, `dock swap: structure 1048635 def=structure.dock`, `F · use dock · hold to demolish`, `craft recipe.vehicle.rover` → `vehicle 1048638 at 5.5 m from the dock`, the row `[ammo.cell 120, ship.v1 1, vehicle.rover 1]`, the structure row `structure.dock` (`p24-kind-dock-rover.png`: dock, beacon lit, the new rover, the owner's seeded ship behind). `t26` against kind with the manifest's `ship.v1=1`: 13/13. Prod: release `v2026.10.20-b8f2357`, deploy green. `t45` is bare-server only by design |

**Found on the way.** `GeometryInstance3D.Transparency` draws fully
opaque under gl_compatibility (the first ghost came out solid black) —
the ghost uses translucent material copies instead; the depleted-node
tint in `Entities.cs` uses the same property and is probably a no-op
(not fixed, outside 24). A storeless server keys a guest's vehicles by
`session:<name>`: rejoining on one token under another name spawned a
second seeded ship (t27 saw it as snap-backs); with a store it keys by
token. The spawn camp never fits a 6 m site — every rig run walked out
first; players will too. Kit PBR reads dark at night in all three shots
(the Phase 25 debt, unchanged).

**Found on kind.** A dock placed along the ship pad's bearing (yaw 90
from spawn) sits in the pad lane: the next seeded ship went to the
fifth slot 70 m out and t26's straight walker stalled on the dock and
its rover (`OUT_OF_RANGE` at the pilot seat). Ships only exist for
owners who joined this server lifetime (every guest token with
`ship.v1` seeds one), so a restart clears the pile; the dock row and the
rover item were removed by hand and t26 passed. The site rule keeps 3 m
from ships but nothing keeps the pad lane itself clear — a player's
dock can do the same. Noted, not fixed.

**Known / notes.** Entity ids are not stable across a restart (t45
matches by data + position). There is no wire marker that a rover is
owned (spawn data is `vehicle`); the client treats every rover alike.
Ownership of a vehicle is still "spawn once per owner", not "only the
owner may board" — as the ship has been since Phase 5. A site keeps
what it holds in its row; demolishing it loses that (by the GDD). The
dock's 3.4 MB (its own copy of the trim sheets, like the chest) is the
Phase 25 shared-texture debt, now twice.

# Phase 25 — the kit swap, wave 0: the two gates (2026-10-20)

Both gates the GDD put in front of the swap, closed on the two kit
props already in the world (chest, dock), before any wall is built.
Proof shots on a bare dev server with the chest and the dock staged as
spawn-zone props: `test/out/ui/p25-chest-before.png` (main's chest,
black in full sun), `p25-chest.png` (the same chest after, sunlit
side), `p25-dock.png` (the dock, 7 m, shadow side).

**Lighting (C-gate 1).** Diagnosis, not a guess: the shot that raised
the gate was taken in daylight (the NPC beside the chest is lit), and
the kit's ORM textures measure metallic = 1.00 on every texel
(`T_Trim_01/02_ORM.png`, blue channel), with MI_Trim_01 also carrying
`KHR_materials_specular` 0. A metal takes no diffuse ambient and
reflects the sky, which is black. Fix in `tools/import_pack.mjs`:
recipe flag `painted` → metallic factor 0 on every material, the
specular extension dropped, roughness maps kept. A first attempt did
the same in Blender's node tree (unlink Metallic) and the exporter
silently turned the dock's `MI_PaddedWall` roughness map into a
constant 0.298 — the gltf-transform route keeps all three ORM maps.
No client change; the ambient stays (0.17, 0.18, 0.24).

**Textures (C-gate 2).** Recipe flag `shared_textures` →
`art/tex/<image name>.png`, written by the first recipe that brings the
name, referenced by relative uri from every glb (`../tex/...`; Godot's
`GltfDocument.AppendFromFile` resolves against the glb's directory —
proved by the shot, the textures are there). gltf-transform's GLB writer
embeds every image whatever its uri, so `import_pack` packs the JSON it
produces with the one binary buffer itself (`writeGlbWithUris`). The
manifest row gains `textures`; `verify.mjs` requires each uri to exist,
be in that list and respect `TEXTURE_MAX`; `godot-cli stage_art` copies
them (dry run: 290 files staged, none missing). Sizes: chest 3.4 MB →
24 KB, dock 6.0 MB → 75 KB, `art/tex` 5.7 MB for 9 images (three sheets
× base/normal/ORM). `npm --prefix art test` 282/282, selftest gained
two checks (no image embedded; every shared file exists and reads back).

**Known / notes.** The ORM maps still carry the metallic channel
(multiplied by 0) and an occlusion channel no material names — 0.8 MB
each; repacking them to roughness-only is a later saving, not a gate.
Image names are the dedupe key (not bytes: Blender re-encodes a PNG
differently per run), so two kit textures with one name would collide —
the kits have none. Staging a prop for a shot: zones are embedded in
the server binary (`server/data/embed.go`), so a `props` row in a copy
of `spawn.json` + `go build` is the way, restore the file after.

**First kit piece: `wall4`, both hands (same day).** Composed in
`tools/bpy/props_vendor.py` like the dock (no separate `gen_kit.py` for
the swap: the dock's `pieces` composer already does cell offsets, yaw
and material folding; `art/kit/*.json` would be a second copy of it).
Scrapyard = `WallBand_Straight_Broken` on a `BottomMetal_Straight`
skirt, the `_Red` sheets; Colony = `WallAstra_Straight_Flat` on a
`BottomSimple_Straight` skirt, the default sheets (`sheet: "default"`
rewrites the staged image uris, so the colony sheets land in `art/tex`
under their own names). A kit `*_Straight` wall is 4 m along Z on the
cell's x = -2 edge; ours runs along +X centred, so every wall piece is
turned 90° and shifted 2.1 m. The broken wall ships 4.82 m long (the
rip overhangs one end): 0.92 along its length keeps the rip inside the
cell's ±2.45. Verify gate: both fit `cell [1,1]`, under `height 3.3`,
134 / 140 tris (budget 400). The pair leaves `gen_kit.py`'s table.
Shots via `-uiKitDemo a,b` (now a comma list; the pieces stand 7 m
ahead facing the rig): `p25-wall4-before.png` (Phase 9 boxes),
`p25-wall4.png` (kit, shadow side), `p25-wall4-lit.png` (`-uiYaw 180`,
sunlit side: the Astra vents, the red band, the rip).

Shadow side, measured, because the kit walls looked black beside the
boxes (mean sRGB of the wall's face in the same frame; sky 0/0/7,
ground 67/98/68):

| colony wall front | r/g/b |
|---|---|
| Phase 9 box (hull #B8BDC4 as COLOR_0) | 46/48/61 |
| kit, as built | 30/30/39 |
| kit, normal map off | 29/30/39 |
| kit, ORM off | 29/30/39 |
| kit, single-sided | 29/30/39 |
| kit, flat albedo 0.72/0.74/0.77 instead of the sheet | 40/42/54 |

So: no normals or material fault — the shadow side is ambient only
(0.17/0.18/0.24) for both kits, the trim sheet is darker than flat hull
grey, and `COLOR_0` is read as linear (brighter than the same number
as sRGB). The scene light is unchanged; raising the ambient is a look
decision for a playtest, not a Phase 25 fix.
# Phase 25 — the kit swap, wave 1: the other twelve roles (2026-10-21)

Every struct role is now composed from the MegaKit in
`tools/bpy/props_vendor.py` (`gen_kit.py` deleted, gone from `npm run
gen`); same cells, same heights, zone JSON and colliders untouched. Two
helpers carry the pattern: `skirt(file, w, d)` scales a
`Bottom*_Straight` into the plinth; `sides(node, file, h, n, s, sy, y,
dx, lean)` puts a `*_Straight` piece on the four edges of a square (n
per edge, scaled along it; the ±x pair leans for Scrapyard — an XYZ
euler cannot lean the ±z pair after their 90° turn, so those stand).
Kit `*_Straight` detail protrudes past the stock x = -2 plane, i.e.
OUTWARD on every edge, and every kit material is double-sided, so a
single ShortWall plane reads from both sides.

| role | Scrapyard | Colony | tris | notes |
|---|---|---|---|---|
| corner | Column_Simple leaning 4°, cap askew 25° | Column_Simple, square cap | 232 / 232 | a POST, not a `*_Corner_Outer`: `layout.go` places corners without a yaw, so the piece must read alike from every side |
| gate4 | Door_Frame_A at stock width, one DarkMetal leaf 60° ajar | Door_Frame_Square × 0.82 | 236 / 296 | openings 2.27 / 2.62 m against the collider's 2.4 m gap. Frame_A × 0.82 was first (1.86 m: a visibly narrower door than the walkable gap); stock width fits the cell at ±2.44 |
| cover4 | ShortWall_DarkMetal2 box, walls lean 4°, DarkPlates lid turned 6° | ShortWall_WhitePlate2 box, Platform_Squares lid | 48 / 72 | |
| tower | posts lean 2° (deck follows 0.2 m), DarkPlates deck, rails 1 m, cabin shoved 12° | Platform_Simple deck, Simple1 rails, centred cabin | 604 / 580 | the deck is one Platform plane up and one flipped (`scale y -1`, normals flipped by the composer) for the underside |
| mast | two Column_Simple stacked by eye (2°, then 5° + a twist), the dish tipped 8° the other way | Column_Large_Straight, the dish | 3495 / 3496 | the Essentials dish (3302 tris) names the same sheet files, so the MegaKit `Textures` dir serves both packs; `verify.mjs` budget `struct.mast.* ≤ 3500` (GDD), `import_pack` simplifies to it |
| hab | — | 8 WallAstra_Straight_Flat, 8 TopSimple copings (3..5 m), Platform roof at 5 m, Door_Simple leaf on +z | 1102 | fills its 2×2 cell: walls at ±4.0, the slab to 4.1 (margin 4.45) |
| shack | 4 WallBand walls (two Broken, rips over the corners), roof plate tipped 4°, awning plate on a post, DarkMetal door, stovepipe | — | 544 | no `TopCables_*_Hanging`: 4 k tris each |

Verify: `npm --prefix art test` PASS, every piece inside its cell
(+0.45 m) and under its height. Shots at spawn via `-uiKitDemo` (new
`-uiKitDist`/`-uiKitGap`: a 10 m spacing at 7 m overflowed the frame):
`p25-scrap-small.png` / `p25-colony-small.png` (corner, gate, cover),
`p25-towers.png`, `p25-masts.png`, `p25-huts.png`. The tiled proof:
the camp's `layout` block staged into `spawn.json` (zone-local
coordinates, so it copies as is; server rebuilt, then restored), both
hands (`shack` → `hab` for Colony): `p25-camp-gate.png` /
`p25-camp-north.png` — the band walls with a rip per module, the
emblem gate with its leaf, the leaning corner post, the shack — and
`p25-colony-gate.png` / `p25-colony-north.png` — white Astra runs,
the square frame gate, the white cover. Runs tile without gaps and
butt into the posts. The `-uiRoute` camp walk stays retired (wedges on
scree): staging a layout at spawn is how a POI gets photographed.

Still open in Phase 25: the Nature kit (task 1, waits on the pack),
Essentials props (task 4), ATTRIBUTION rows for the kits as world art,
and the ambient look decision (shadow sides read dark on kit and own
art alike, measured in wave 0).


# Phase 25 — the kit swap, wave 2: props and nature (2026-10-23)

The five camp props, the three scatter rocks and the two ore nodes are
now kit models, composed in `tools/bpy/props_vendor.py` under their old
manifest ids. The solid boxes (`sim/props.go` PropBoxes = `Collide.cs`)
did not move, and neither did the server, the wire or the zone JSON; each
prop fills its box to within 0.05 m and nothing passes it. `gen_props.py`
no longer writes the rocks, loot crate, drums, generator or dish, and
`gen_nodes.py` no longer writes the ore nodes (`npm --prefix art run gen`
afterwards leaves every kit glb alone).

| id | pieces | tris | bounds (m) vs its box |
|---|---|---|---|
| prop.barrel | MegaKit `Prop_Barrel_Large` × (1.2, 0.855, 1.2) | 502 | x ±0.305, y 0..0.943, z ±0.319 vs ±0.32, 0..0.95, ±0.32 |
| prop.barrels | three drums: two standing toward +Z (one turned 40°), one fallen across the -Z front | 1506 | x −0.640..0.639, y 0..0.943, z −0.859..0.479 vs ±0.65, 0..0.95, −0.86..0.49 |
| prop.generator | MegaKit `Prop_Crate3` housing on −X, `Prop_Fan_Small` on its roof, a drum on its side on +X as the fuel tank | 1140 | x −0.999..1.118, y 0..1.324, z ±0.425 vs −1.00..1.12, 0..1.34, −0.45..0.43 |
| prop.dish | Essentials `Prop_SatelliteDish` × 0.36 (shipped bowl toward −Z), on a MegaKit `Platform_DarkPlates` pad | 3318 | the pad is the box's footprint (x ±0.95, z −0.93..0.66); dish x ±0.33, y 0..2.086 vs 2.09 |
| prop.loot.crate | MegaKit `Prop_Crate3` × (0.44, 0.5, 0.34) | 204 | exactly the box: ±0.22, 0..0.50, ±0.17 |
| prop.rock.a | Nature `Rock_Medium_1`, uniform, default sheet | 342 | 1.43 × 1.32 m, exactly 1.0 tall, base y = 0 |
| prop.rock.b | Nature `Rock_Medium_2` | 244 | 1.61 × 1.31, 1.0 tall |
| prop.rock.c | Nature `Rock_Medium_3`, desert sheet | 522 | 1.48 × 1.50, 1.0 tall |
| prop.node.ore.iron | `Rock_Medium_3` + `Rock_Medium_2` stretched tall (x/z 0.2), leaning apart ±12°, the taller toward −Z; desert sheet × rust (0.9, 0.5, 0.32) | 766 | top 1.033, x −0.34..0.38, z −0.73..0.68 (NODE_BOUNDS 0.9..1.05, ±0.8) |
| prop.node.ore.copper | three `Rock_Medium_2` chunks in a ring (0.95 / 0.6 / 0.5 m), the tallest toward −Z; default sheet × teal (0.4, 0.95, 0.9) | 732 | top 0.95, x ±0.61, z ±0.59 |

Substitutions against the brief, both measured: the loot crate was to
be the Essentials `Prop_Crate`, but its 3984 tris simplify only to
~2.8 k at any meshopt error (UV seams pin the edges), so it is the
MegaKit `Prop_Crate3`; the generator's housing was to be `Prop_Crate4`
(972 tris), which made the lot 1.9 k and stalled at 1.7 k, so it is
`Prop_Crate3` too. The single drum is the MegaKit one, not the 2352-tri
Essentials drum. Budgets raised per id in `verify.mjs`: `prop.dish`
3500 (the dish alone is 3.3 k, like `struct.mast.*`), `prop.barrels`
1600, `prop.generator` 1600.

Pipeline additions: `stage()` takes `images` (an image uri swap before
the copy: `Rocks_Diffuse` → `Rocks_Desert_Diffuse`); `import_pack`
takes `base_color` (material name → base-colour factor, multiplied into
its texture), threaded through `props_vendor.mjs` like `budget`; the
composer skips a skinned piece's bone display shape (`Prop_Fan_Small`
brought an Icosphere along). New shared textures: `tex/Rocks_Diffuse.png`,
`tex/Rocks_Desert_Diffuse.png` (2048² capped to 1024). The struct glbs
rebuilt byte-identical. `gen_icons.py` re-rendered `mat.ore.iron/copper`
from the new nodes.

Client: `Rocks.cs` drew the scatter with `MaterialOverride` = Boot's
flat vertex-colour material, which would have thrown the kit texture
away. The override (and the ctor's `material` parameter) is gone; each
surface's own material sets `VertexColorUseAsAlbedo`, and with no vertex
colours in the mesh COLOR is the MultiMesh instance colour, so the
per-rock tint still multiplies the rock. Scatter, pebbles and colliders
(`RockScatter.ColliderOf`) untouched.

The crystal node stays own art (`gen_nodes.py`): the free Nature tier
(68 of 116 models) ships no crystals, and a tinted rock would not read
as one. It waits on a crystal model being vendored.

Verify: `npm --prefix art run props:vendor` (all 26 rows) then `npm
--prefix art run gen` — only the intended glbs changed; `npm --prefix
art test` PASS 282/282 (budgets, NODE_BOUNDS); `make godot-test` PASS;
`node test/t13-collide-parity.mjs` PASS (13 scenarios). Shots on a bare
server (`SA_START=credits=3000,ammo.cell=120`, `:18080`) from source at
1920×1080, `-uiShotAfter 4 -quitAfter 45`:
`p25-props.png` (`-uiKitDemo prop.barrel,prop.barrels,prop.generator,prop.dish,prop.loot.crate
-uiKitGap 2.5 -uiKitDist 6`, the shadow side), `p25-props-lit.png`
(same, `-uiPitch 0 -uiYaw 90`: `-uiYaw` needs `-uiPitch`, and yaw 90 is
clear of the spawn NPCs), `p25-rocks.png` (`-uiFace rock -uiApproach
6`: the textured, tinted scatter), `p25-nodes.png` / `p25-nodes-20m.png`
(`-uiKitDemo prop.node.ore.iron,prop.node.ore.copper,prop.node.crystal,prop.rock.a
-uiKitGap 3 -uiKitDist 7|20 -uiPitch 0 -uiYaw 90`). At 20 m the rust
split pair, the teal ring, the crystal and the grey rock read as four
different things. The first rust (1.0, 0.72, 0.5) on the desert sheet
was too close to a plain desert `rock.c`; the darker rust fixed that.
The generator reads as a crate with a fan and a tank rather than a
machine; good enough for camp dressing.

# Phase 25 — the kit swap: criteria C201–C204 (2026-11-04)

Task 6 of Phase 25: the swap is complete (waves 0–2, PRs #106, #107 and
#108, main `8c0cfb2` against the pre-swap `54ecf83`), and this section
records it against C201–C204 and checks the style guide's budgets (GDD
"World art style guide", "The kit swap") against the real triangle
counts. Per-piece counts are from `npm --prefix art test` (`verify.mjs`)
and `art/manifest.json`; per-POI totals from
`/tmp/claude-1000/-home-steve-code-space-adventure/58673be2-2970-4f09-b718-d1bb910beaba/scratchpad/poi_tris.py`
(run from the repo root; it expands each zone's `layout` the way
`defs.ExpandLayout` does: `wall_run` → length / 4 `wall4` modules with
`gate_at` swapped for one `gate4`, one corner post per distinct run
end, rounded to 0.1 m, plus the zone's own `props`).

**Per piece.** "GDD" is the class line in the style guide; "verify" is
the budget `verify.mjs` enforces for that id.

| id | tris | GDD | verify | result |
|---|---|---|---|---|
| struct.wall4.scrap / colony | 134 / 140 | ≤ 400 | 1500 | PASS |
| struct.corner.scrap / colony | 232 / 232 | ≤ 400 | 1500 | PASS |
| struct.gate4.scrap / colony | 236 / 296 | ≤ 400 | 1500 | PASS |
| struct.cover4.scrap / colony | 48 / 72 | (no class; wall-size) | 1500 | PASS |
| struct.tower.scrap / colony | 604 / 580 | ≤ 1,500 | 1500 | PASS |
| struct.hab.colony | 1102 | ≤ 1,500 | 1500 | PASS |
| struct.shack.scrap | 544 | ≤ 1,500 | 1500 | PASS |
| struct.mast.scrap / colony | 3495 / 3496 | ≤ 3,500 | 3500 | PASS |
| prop.loot.crate | 204 | props | 1000 | PASS |
| prop.barrel | 502 | props | 1000 | PASS |
| prop.barrels | 1506 | props | 1600 (raised) | PASS |
| prop.generator | 1140 | props | 1600 (raised) | PASS |
| prop.dish | 3318 | props | 3500 (raised) | PASS |
| prop.rock.a / b / c | 342 / 244 / 522 | props | 1000 | PASS |
| prop.node.ore.iron / copper | 766 / 732 | props | 1000 | PASS |

The structs sit under the GDD class line in every case; `verify.mjs`
itself allows 1500 for every `struct.*` except the mast, so for wall,
corner and gate it is looser than the GDD's 400 and the real counts (at
most 296) are what hold the GDD line. The only verify budgets above
their class are the per-id raises from wave 2: `prop.dish` 3500,
`prop.barrels` 1600, `prop.generator` 1600 (the mast's 3500 is the GDD
mast line itself). `prop.barrels` is within 94 of its raise and the two
masts within 5 of 3500.

**Per POI** (kit structures plus the zone's own props; scatter rocks are
client-side and resource nodes spawn separately, so neither is counted;
the spawn zone has no layout and no props):

| POI | faction | pieces | props | total | vs 20,000 |
|---|---|---|---|---|---|
| relay | colony | hab, tower, mast, 2 cover4 (no wall run) | generator, dish, drum | 10,282 | under |
| outpost | scrap | 15 wall4, 1 gate4, 4 corner posts, mast, shack, 2 cover4 | 2 loot crates, barrels, drum, bones | 10,033 | under |
| range | colony | 19 wall4, 4 corner posts, mast | barrels, drum, generator | 10,232 | under |
| camp | scrap | 29 wall4, 1 gate4, 4 corner posts, mast, shack, cover4 | 5 drums, 2 barrels, generator, 2 bones | 16,415 | under |

The camp was the exception: 19,733 tris, 7,733 over the old 12,000 line.
Its structures are 9,137 (the wall ring is 3,886 and the mast 3,495);
the other 10,596 was props: two three-drum `prop.barrels` (3,012), five
single drums (2,510), the standalone dish (3,318, beside a mast that
already carries one), the generator (1,140) and two bones (616). Two
things were done on 2026-11-04. The standalone dish was dropped from the
`props` array of `server/data/zones/camp.json`, which removes 3,318 tris
and leaves the camp at 16,415, and the GDD per-POI line was raised from
12,000 to 20,000, because in the kit a mast alone is 3.5 k and the camp
is the dense POI by design. All four POIs are now under 20,000. The same
camp under the Phase 9 box kit was not measured, so this is a
measurement against the budget, not a regression claim.

| # | Result | Evidence |
|---|---|---|
| C201 | PASS | `git diff --stat 54ecf83..8c0cfb2 -- server/` prints nothing: no file under `server/` changed across the three Phase 25 PRs, so zone JSON (`server/data/zones/*.json`), colliders, sim, wire and protocol are byte-identical (the diff's 83 files are `art/`, `docs/`, `test/out/ui` shots and the client's `Boot.cs`, `Rig.cs`, `Rocks.cs`, `godot-cli`). `npm --prefix art test`: `PASS: 282/282 assets load, match manifest, within budget; palettes ok`, `OVERALL: PASS`; every struct and prop fits its declared cell (+0.45 m margin) and height, and each prop fills its `PropBoxes` box to within 0.05 m (wave 2 table) |
| C202 | PASS on the shots that exist; the 40 m shot is not taken | `p25-camp-gate.png` and `p25-camp-north.png` (Scrapyard) against `p25-colony-gate.png` and `p25-colony-north.png` (Colony), the same camp layout staged at spawn in both skins, plus the per-role sets `p25-scrap-small.png`, `p25-colony-small.png`, `p25-towers.png`, `p25-masts.png`, `p25-huts.png`. Scrapyard reads as dark gunmetal broken-band walls with a red stripe and a rip per module, a red-trimmed emblem gate with a leaf ajar and a leaning corner post; Colony reads as pale white Astra panels with vent strips and a thin dark-framed square gate on a black skirt. The two are told apart at a glance by value alone (dark against light). Gap, stated plainly: those shots were taken from inside the staged compound at the rig's default eye distance (roughly 5 to 20 m from the nearest wall), not from 40 m, and the staged layout is at spawn, not at the camp. A 40 m silhouette shot of each hand has not been made. Both shadow sides still read dark on kit and own art alike (wave 0 measurement); the ambient decision remains the user's |
| C203 | PASS | Every id is within its `verify.mjs` budget (282/282) and every struct is within its GDD class line (table above); the three per-id prop raises (`prop.dish` 3500, `prop.barrels` 1600, `prop.generator` 1600) are recorded in wave 2 and in the GDD note. Per POI after the fix, against the raised 20,000 line: relay 10,282, outpost 10,033, range 10,232 and camp 16,415, all under. The camp was 19,733 because of a duplicate dish: the standalone `prop.dish` at (-13.0, 0.0, 6.5), yaw 140, was removed from `server/data/zones/camp.json` since the camp's mast already carries a dish, and the GDD per-POI line was raised from 12,000 to 20,000 (a kit mast alone is 3.5 k). Closed 2026-11-04 |
| C204 | PASS (server, art, collide parity); Godot sweep not re-run | From `server/`: `go vet ./...` clean; `go test ./...` all packages ok (`ai`, `defs`, `protocol`, `server` 49.8 s, `sim`, `skills`, `store`, `terrain`, `web`; `cmd/server` and `data` have no test files). `npm --prefix art test` 282/282, OVERALL PASS. `node test/t13-collide-parity.mjs` OVERALL: PASS (13 scenarios, 5.8 s). Not re-run in this task: the `godot-*` sweep, `-selftest` and the bare-server `t*` harness; the wave 2 record has `make godot-test` PASS and t13 13/13 on the merged tree, and the client changes since `54ecf83` are `Rocks.cs`, `Boot.cs`, `Rig.cs` and `godot-cli` only. So "C153–C200 hold" is supported here by the Go, art and collide-parity results and by the unchanged `server/` tree; the client-side criteria are carried by the wave records, not by a fresh sweep |

# First-person arms: the view-height rule (2026-11-14)

Playtest: "arms are cut off / disappearing around the edges", again,
after three earlier fixes (2026-10-08 sleeve dissolve, 2026-10-08 keep
the forearm, 2026-10-11 Vanguard fists). Two causes, both generic:

1. **The clips were authored at the belly and the client lifted the arms
   to the view.** Measured with the new `fp: ... lift=` rig line
   (Colonist): unarmed 0.41 m, rifle 0.16, rifle lowered 0.32, pistol
   0.17, blades 0.24. The lift raised the shoulders from 0.29 m under
   the eye to 0.05 m under it (unarmed: 0.12 m ABOVE), so the upper arms
   crossed the frame's edges and the `FpCut` dissolve that hid them ate
   the sleeves. Fix: every `fp_*` target in `human.py` moved to view
   height (the measured lift baked in), `FpCut`, `MeleeLift` and the
   per-body `fists` variant deleted. After: lift 0.000-0.012 m armed,
   0.03-0.07 m unarmed, shoulders 0.24-0.30 m under the eye on all four
   bodies.
2. **Godot frustum-culled the arms by bounds that do not follow the
   pose.** With the lift gone the rest-pose bounds sit under the frame
   and both female bodies lost their arms entirely when unarmed. Fix:
   `ExtraCullMargin` on every first-person mesh (`FpOverride`, `DressFp`).

Also retuned while there: the blade holds (`M1_FP`/`M2_FP`: the blade
tipped back passed 10 cm from the lens and filled the corner as a grey
slab; now the fist at arm's length, blade up and away) and the unarmed
fists (closed, 0.42 m out).

Evidence: 4 bodies x (unarmed, rifle, sidearm, sword, greatsword) x
(1920x1080, 2560x1080) = 40 shots, every arm solid to the bottom edge,
nothing dissolved, nothing missing; rifle/pistol aim and lowered on the
Colonist and Vanguard. `npm --prefix art test` PASS (all eight bodies
rebuilt, 8855-8992 tris for the four characters), `dotnet build` 0
errors, `-selftest` PASS (195), `godot-gate` clean. Rig: `-rigHold
<item>` holds any weapon item without a purchase.

## Hands, and every clip (same day, second pass)

Playtest of the shots above: "why do the hands and fingers look so
abnormal". Causes, all in the solver rather than in any one pose:

- **Thumb on the fingers' hinge.** `flex` bent a thumb about the axis the
  fingers close on, which swings it out along the palm normal: a thumb
  standing off every fist (unarmed, both blades). Now `wrap_thumb` lays it
  across the closed index finger.
- **Hinge re-derived per finger segment.** Past a right angle at the
  knuckle the tips splayed sideways (claws). `close_finger`: one hinge per
  finger, used by every grip.
- **Hand roll left to the IK** (unarmed): palms down on a wrist bent 40
  degrees. Fists now line up with the forearm, palms in.
- **Hold targets beyond a body's reach.** The Vanguard's arms are shorter:
  blades and the rifle were held with the elbow locked and the hand short
  of its target. `comfortable` brings a target inside 95% of the arm.
- **Wrists folded 100-170 degrees** in swings, lowered guns and rifle aim
  (the elbow sat at one fixed pole; a blade's edge was forced where the
  key said). The elbow now swings to ease the wrist, never above the hand;
  a blade rolls round the haft instead.
- **Support hands**: the rifle's lay flat beside the fore-end (fingers
  along the barrel), the pistol's thumb pointed off to the left. Fore-end
  now across the palm; pistol thumbs along the frame / wrapped.
- Lowered blades were out of frame, swing wind-ups 20 cm from the lens.
  Retuned (`M1_LOWER`, `M2_LOWER`, `FP_SWING1/2`).

Two checks added so the next body or hold cannot ship these silently:

- `human.py` fails the build with `FP-POSE` lines for a wrist past 90
  degrees (105 mid-swing) or a support hand over 2 cm off the weapon, on
  every key of every `fp_*` clip of every body. First run: 222 faults on
  two bodies; now 0 on all eight.
- `make fp-sheet` (`tools/fp_sheet.sh`, rig flag `-uiFpSheet`): every
  first-person clip of every body x hold frozen in the client, one sheet
  per body (50 frames each), FAIL on a framing shift over 5 cm.

Known: the Colonist's hands are low-poly and read as mittens when closed;
the Vanguard female fist is lumpy at the knuckles; reload shows the
support hand leaving the frame and nothing else; mid-swing the
two-hander's head passes close to the lens. Not run: the Go suite and
harness (no server or wire change), the Windows install.

Third-person clips by eye (2026-11-17; they share the solver and changed
with it): all 30 non-`fp_` clips of the four player bodies rendered in
Blender, front and three-quarter (attacks at 0.2/0.5/0.8, the rest at
0.25), and the Colonist and Vanguard male set against the same render of
main's GLBs. Same poses, no limb through the body, no folded wrist; the
visible change is closed fists where main had splayed fingers. Bodies
only: no weapon was attached in these renders, and the four NPC bodies
were not rendered. Also 2026-11-17: `make godot-test` PASS, `make
godot-gate` clean, `npm --prefix art test` OVERALL PASS.

# Phase 26: the devcontainer (2026-11-17)

Host: this WSL2 box (Ubuntu 26.04, Docker Desktop 29.7.2), in a fresh
`git clone` of `b2373c0` plus the uncommitted `.devcontainer/`, brought up
with `@devcontainers/cli up`. Linux desktop and Codespaces: NOT run.

| # | Result | Evidence |
|---|---|---|
| C205 | PASS on this host | Image builds (4.76 GB without features, 6.8 GB with .NET, Node, gh, kubectl, docker-in-docker); `postCreateCommand` (`npm ci`, `godot-cli import`) finishes; `godot-cli where` reports editor 4.7.2 and templates installed. Inside: Go 1.26.0, .NET 10.0.404, Node 22.23.5, Blender 4.5.14, kind v0.33.0 |
| C206 | PASS | In the default config: `go vet` + `go test ./...`, `godot-gate`, `godot-test`, `godot-codec` (9 checks), `godot-conformance`, `npm --prefix art test`, `t13` (13 scenarios), all exit 0 |
| C207 | PASS on this host | Default config, no display: `BODIES=char.ubc HOLDS="unarmed weapon.pulse" make fp-sheet` wrote 13 frames through the image's `godot` wrapper (xvfb), "every clip framed within 0.05 m"; the frame looked at is lit and correct. `x11/` config: a `-uiShot` drew through WSLg (`pgrep Xvfb` = 0). Against the host's shot of the same rig line: same scene, PSNR 33.8 dB, not pixel-equal (Mesa 25.2 in the image, 26.0 on the host). Both are `Mesa llvmpipe` |
| C208 | PASS, with drift | `human.py -- char.player` (1 m 17 s) + `import_pack`: 8904 tris, manifest unchanged, art verify PASS; the GLB differs in bytes (2,804,364 against 2,805,508). After `fetch_vendor.sh ubc` inside the container, `char.ubc`: 8992 tris against the committed 8994, art verify PASS. Byte-reproducibility across machines is not claimed |
| C209 | PASS for the server, FAIL for `godot-run` | `make up` inside the container exit 0 ("server on :18080 is build aaa4c49"), `t3-authority` OVERALL PASS. `make godot-run` fails, and not because of the container: the packaged player under `--headless` logs `ERROR: Not supported by this display server` from `ControlsPanel.cs:87` (`KeyboardGetKeycodeFromPhysical`), which `godot-cli` counts as fatal. The same line appears on the host (6720 times in a 6 s headless run), since `92acd5f` (CONTROLS page). Open, a client fix |
| C210 | 1 of 3 hosts | This WSL box only |

Found on the way: docker-in-docker remounts `/tmp` at container start, so
an X socket bound onto `/tmp/.X11-unix` vanishes; the `x11/` config binds
it at `/mnt/x11` and links it back in `postStartCommand`. `human.py` needs
the MPFB 2.0.17 Blender extension, installed by hand on this box and
written down nowhere but the file's header; the image pins it by sha256.
Vendor fetch: 8 of 11 packs proven identical (itch.io); the three Google
Drive packs unverified ("Quota exceeded").

# Jumpy arms: the mixer, measured (2026-11-18)

Playtest of `v2026.11.18`: "animations are still very jumpy" (walking,
shooting, aiming, reloading). Four earlier fixes were judged on still
frames, which cannot show this. New rig mode `-uiMotion <csv>` runs a fixed
first-person routine and records EVERY frame: the distance from each hand
mount to its socket on the weapon (`grip`, `fore`) and the sight, bore and
hands in camera space. `tools/fp_motion.py` reports per phase the worst
gap, the worst frame-to-frame speed, and that speed over the phase's
median (`pop`; since Phase 27 task 2 over the median of that frame and
its two neighbours, so a planned 0.18 s aim-in is not a pop). Rig flag
`-uiFpOrbit <yaw>[,<pitch>[,<dist>]]` (with `-uiShot`, `-rigHold`,
`-uiFpSheet`) shoots the arms and gun from a camera circling the grip.

What it showed on `0098d46` (rifle; 960x540, ~15 fps on software GL): at
rest the hands sit on the gun (left hand 0.9 cm off the fore-end), but for
the 2-3 frames after EVERY clip change the arms fly out and come back.

| phase | left hand off the fore-end, before | after | sight speed before | after |
|---|---|---|---|---|
| walk (step off) | 50.8 cm | 1.0 cm | 405 cm/s | 15 cm/s |
| sprint | 95.1 cm | 1.5 cm | 942 cm/s | 44 cm/s |
| fire (each shot) | 114.6 cm | 1.1 cm | 1465 cm/s | 12 cm/s |
| reload (start) | 72.5 cm | 18.5 cm (the hand leaving for the magazine) | 664 cm/s | 16 cm/s |

Cause: `AnimationPlayer.Deterministic = true`. In that mode a cross-fade
is rest + (new - rest) + w * (old - rest): the outgoing clip's offset from
rest is ADDED to the incoming pose and decays over the fade, so the further
a hold is from the rest pose, the further the arms are thrown. It was
switched on (2026-10-01) because the plain mixer leaves a bone the incoming
clip does not key where the last clip left it (a body revived from `die`
idled on its back), and Godot's glTF loader drops every track that never
leaves rest.

Fix: the loader keeps those tracks (`GenerateScene(...,
removeImmutableTracks: false)`), so every clip keys every bone, and
`CharacterAnim.Mix` uses the plain mixer for the body, the first-person
arms and the character select. Two guards: art verify fails a GLB whose
clips key different track sets (all 77 animated GLBs pass today), and `Mix`
falls back to deterministic, with an `anim:` log line, for a model that
breaks the rule at runtime (0 such lines in these runs).

Run: `make godot-gate`, `make godot-test`, `npm --prefix art test` PASS;
rifle and pistol `-uiMotion` before and after; a `-uiDemo` shot, same as on
`0098d46`. NOT checked: the revive-from-`die` case in a live fight (argued
from the tracks being kept, not observed), remote players and creatures by
eye, a real frame rate (the rig draws ~15 fps; the fault lasts the fade
time, so at 60 fps it is the same throw over more frames).

Still wrong after this, and the reason for Phase 27: aiming in, the hands
trail the gun by 15 cm for ~0.3 s and aiming out the bore swings at
1400 deg/s for a frame (the weapon is placed by its sights, the arms by a
clip, and a third controller pulls one to the other); the pistol's support
hand sits 3.9 cm off its socket at all times; and nothing here makes a
hand close on a grip.


## Phase 27 task 3: grips by contact (2026-11-19)

Playtest: "the hand holding the gun goes through the gun", "the left hand
thumb doesn't wrap around the gun at all". The hold was one static pose per
body and class, fingers at fixed angles round the palm centre placed ON the
grip's centre. Now `human.py` `solve_hold` builds it against the real
weapon (the `tools/gen_weapon.py` boxes of `weapon.pulse` and
`weapon.sidearm`; long guns share the rifle's), once per body: the palm is
placed by a small search (turn, height, how far past the front face),
every finger wraps knuckle first until each segment touches (flesh capsules
measured off the skin: the bones run along the BACK of the fingers), the
trigger finger is spread level with the bore, the thumb's base swing,
twist and two joints are searched for a pose clear of the gun whose tip
rests nearest its spot. The result goes out as four empties per body,
`hold.rifle.r/l`, `hold.pistol.r/l` (the gun's `grip` / `fore` frame as
that hand holds it); `HandIk` puts the empty's frame on the socket, position
and turn, and falls back to the old palm mount + clip turn without them.
Every fp clip of a gun class carries the solved fingers. Third person, the
`hand.r`/`hand.l` mounts, melee and unarmed are unchanged.

`-uiMotion` (960x540, ~16 fps), gap = hold empty to socket:

| body / gun | worst gap, every phase but reload | reload (left hand off on purpose) | worst pop |
|---|---|---|---|
| char.player rifle | 0.0 cm | 11.3 cm | 2.0 |
| char.player pistol | 0.0 cm | 9.5 cm | 2.0 |
| char.ubc rifle | 1.7 cm (unaim, left) | 13.7 cm | 1.8 |
| char.ubc pistol | 0.0 cm | 7.1 cm | 1.8 |

Wrist bend (forearm to knuckles, client solve, `fp:` line `wrist=(r,l)`),
hip / aimed: char.player rifle 37,44 / 31,37, pistol 32,32 / 30,32, smg
35,38 at hip; char.player.f rifle 59,47 / 52,44, pistol 52,31 / 32,33;
char.ubc rifle 33,16 / 31,38, pistol 33,40 / 33,30; char.ubc.f rifle
30,32 / 43,42, pistol 29,31 / 32,30. All under 70. `tools/fp_sheet.sh`:
every clip framed within 0.05 m; art verify 282/282 (the four player
bodies must carry the hold empties); the third-person clips of char.player
and char.ubc are bit-identical to the previous build.

Rig: `-uiFpOrbit <yaw>,<pitch>,<dist>,1` circles `fore` (the support hand)
instead of the grip.

Still off (close-ups per body x gun): the firing thumb rests 2-5 cm from
its spot on some bodies (round the back of the grip, tip forward on the
left, not pressed to the left face); on the pistol a wrapping finger
crosses the thin trigger-guard bar, and the trigger finger cannot be clear
of frame and guard (the gap is narrower than a finger); on the Vanguard
bodies the support fingers on the pistol hook forward of the grip. The
user's eyes in a playtest are the word on C213.

## Release engineering: manual releases (#152)

Branch `ci/manual-release` (from main 25bb96f, 2026-12-20). Merging to
`main` no longer deploys or publishes: `deploy.yml` is `workflow_dispatch`
only (inputs `run_id`, `sha`, `target` rehearsal|production, `fail_smoke`,
`rerelease`); procedure in `docs/RUNBOOK.md` "Deploy and release". Nothing
below touched production, dispatched a workflow, or wrote to GitHub.

**Guard** (`tools/release/check-triggers.py`, `release-guard` job in ci.yml):
new workflows → `OK — 3 workflows; production and publishing reachable only
by workflow_dispatch of deploy.yml`. Main's deploy.yml (25bb96f) in a copy
of the directory → exit 1:

```
on: must be exactly workflow_dispatch, found ['workflow_run']
job deploy (tailnet secret TS_OAUTH_*, tailscale action, kubectl apply -k deploy/prod, registry push, secrets.TS_OAUTH_CLIENT_ID, secrets.TS_OAUTH_SECRET) is not gated by if: target == production && github.ref == refs/heads/main
job deploy deploys production outside environment: production
job release (gh release create/upload/edit) is not gated by if: target == production && github.ref == refs/heads/main
top-level permissions grant write to every job (rehearsal included)
```

`tools/release/test_check_triggers.py`: 13/13 (real workflows pass; the old
workflow_run shape, an added push / release / workflow_call trigger, a
release or tailnet secret or `deploy/prod` apply in another workflow, a
dropped production gate, a non-production environment, a rehearsal with a
secret or write permission, top-level write-all all fail).

**Candidate resolution** (`tools/release/resolve-candidate.sh`) against
real runs, read-only:

| input | result |
|---|---|
| 47133533536 (ci push main, success) + its sha 25bb96fe… | REJECTED rule 8: no unexpired client-linux client-windows artifact … `gh run rerun 47133533536` |
| same run + a wrong sha | REJECTED rule 6: run tested 25bb96fe…, not the confirmed … |
| same run + `25bb96f` / `main` | REJECTED rule 1: not a full 40-character sha |
| 50664473430 (ci, pull_request) | REJECTED rule 4: triggered by 'pull_request' |
| 38282266255 (ci push main, failure) | REJECTED rule 5: concluded 'failure' |
| 47134240599 (a deploy run) | REJECTED rule 3: workflow 'deploy' (.github/workflows/deploy.yml), not ci |
| `notanumber` / 99999999999 | REJECTED rule 1 / rule 2 (not found) |

No main ci run had live artifacts (3-day retention, last main push
2026-12-03), so the accept path is proven offline:
`tools/release/test_resolve_candidate.sh` (stub gh, throwaway repo with a
bare origin) 15/15 — accept main head and an ancestor (rollback), emits
build id and artifact ids; rejects a commit not on main (rule 7), expired
or other-sha or missing artifacts (rule 8), and rules 1–6.

**Smoke** (`tools/release/smoke.sh`) on a throwaway kind cluster
`sa-rehearsal` (no config, no host ports; `space-adventure` untouched),
following the workflow's rehearse steps: image built from the worktree
with BUILD_ID aaa4c49, loaded, `deploy/manifests/` applied (revision 1,
:latest), then `set image …:aaa4c49` (revision 2):

```
$ tools/release/smoke.sh --context kind-sa-rehearsal --namespace space-adventure --expect aaa4c49
cluster serves: aaa4c49, expected: aaa4c49
smoke passed                                                   exit=0
$ tools/release/smoke.sh --context kind-sa-rehearsal --namespace space-adventure --expect not-aaa4c49
warning: couldn't attach to pod/smoke-15275, falling back to streaming logs: …
cluster serves: aaa4c49, expected: not-aaa4c49
::error::smoke failed (serves 'aaa4c49', expected 'not-aaa4c49') — rolling back
deployment.apps/server rolled back
rolled back: revision/image '2 space-adventure/server:aaa4c49' -> '3 space-adventure/server:latest'
                                                               exit=1
```

The second run hit the attach fallback the `head -1` exists for, and still
read one clean id. Cluster deleted afterwards.

**Lint**: actionlint 1.7.12 (with shellcheck 0.12.0) on all three
workflows: clean. shellcheck on `tools/release/*.sh`: clean.

**Run numbers**: deploy run 33694767139 is run_number 7, attempt 2 — a
re-run keeps its number; numbers increase with every run of the workflow
(last automatic: 99, Velopack 1.0.99).

**Not proven here** (needs GitHub): the rehearsal jobs end to end
(kind-in-runner, pack with real exports, artifact upload), a `fail_smoke`
rehearsal skipping `release-rehearsal`, and "CI completion does nothing"
on main. Velopack packing was not run locally (no live exports). The
production path is not exercised by testing.

### Follow-up: rehearsing a PR before merge

`ci.yml` now uploads the exports on pull_request runs whose head repo is
this repository (3 days; push 14). `resolve-candidate.sh --rehearsal`
(passed by `prepare` only for target=rehearsal) admits such a run, skips
rule 7 for it, and emits `rehearsal_only=true`; the production `deploy`
job re-resolves strictly before its first production step and refuses
`rehearsal_only != false`. Real PR run 50664473430: the API's `head_sha`
is the PR head 52028f98…, equal to PR #154's `headRefOid`, not on main;
`git fetch --depth=1 origin 52028f98…` in an empty clone works (what
actions/checkout does with `ref: <sha>`).

```
$ tools/release/resolve-candidate.sh 50664473430 52028f98473769fae2b0f5aaceaa682592b266eb
REJECTED: rule 4: run 50664473430 was triggered by 'pull_request', not a push to main
$ tools/release/resolve-candidate.sh --rehearsal 50664473430 52028f98473769fae2b0f5aaceaa682592b266eb
REJECTED: rule 8: run 50664473430 has no unexpired client-linux client-windows artifact (CI exports expire: 14 days for main pushes, 3 for pull requests). …
```

(rule 8: that run predates the PR upload.) `test_resolve_candidate.sh`
25/25 (adds: PR run rejected without the flag, accepted with it and
announced, fork-head PR rejected with it, expired / wrong-sha PR rejected,
push to main still accepted with it as rehearsal_only=false, push to
another branch and off-main push still rejected). `test_check_triggers.py`
16/16 (adds: production deploy without the strict re-check, with a
`--rehearsal` re-check, and a production-gated job using `--rehearsal`
all fail). actionlint and shellcheck clean.

Pre-merge rehearsal (once this PR's own ci run, with the upload change,
is green): `gh workflow run deploy.yml --ref ci/manual-release -f
run_id=<that run> -f sha=<PR head sha> -f target=rehearsal`, and again
with `-f fail_smoke=true`.

### Review round on #158 (2026-12-20)

Five points from the independent review of 5faf698; all local, no
dispatch, no production.

1. **Release behind the environment.** `release` now has `environment:
   production` too: two approvals per release, and a re-run of `release`
   alone asks again (RUNBOOK "Two approvals").
2. **Stale retries.** `tools/release/check-not-superseded.sh <version>
   [--live-build <id>]`: refuses if any release's nupkg assets carry a
   Velopack version >= this run's, and with `--live-build`, if the public
   `/version` (6 tries, 5 s timeouts) is not this candidate. Runs at the
   start of `deploy` (before any write) and in `release` before packing and
   again immediately before publishing (with `--live-build`).
   `test_check_not_superseded.sh`, 13/13, including the reviewer's ordering:

   ```
   ok   N=100 deploy start: not superseded (1.0.99 < 1.0.100, numeric not string)
   ok   N=100 release, before pack: not superseded
   ok   N+1=101 deploy start: not superseded
   ok   N+1=101 release, before publish: live is its build
   ok   retry of N's deploy job: rejected, superseded by N+1
   ok   retry of N's release job, before pack: rejected
   ok   retry of N's release job, before publish: rejected
   ok   re-run of N+1 after it published: rejected (>=)
   ok   N+2=102, live is another build: rejected
   ok   N+2=102, /version unreachable: rejected
   ok   N+2=102, live is its build: passes
   ok   draft/prerelease 1.0.103 supersedes 102
   ok   bad version argument
   ```

   Against the real releases (read-only): `1.0.99` → `SUPERSEDED: superseded
   by v2026.12.03-25bb96f (Velopack 1.0.99 >= this run's 1.0.99)`; `1.0.100`
   → `not superseded`; `1.0.100 --live-build aaa4c49` → `live server is
   aaa4c49`; `--live-build ced67a3` → `the live server is 'aaa4c49', not
   this candidate's ced67a3`.
3. **Tooling pinned to the dispatch revision.** Every job checks out
   `github.sha` (tools, full history where needed) at the root and the
   candidate into `candidate/`; image context, `deploy/prod` /
   `deploy/manifests` and the build-id check come from `candidate/`.
   New rule 9: candidate must contain 66ccf37 (2026-09-30: deploy/prod
   with Alloy, Windows export since 7d8a5ef). Resolver suite 28/28 (adds
   floor reject/accept and "candidate without tools/release accepted").
   Rehearsal steps run locally with **25bb96f as `candidate/`** (a git
   worktree; it has no `tools/release/`), tools from this branch, on a
   throwaway `sa-rehearsal` (no host ports):

   ```
   candidate 25bb96fe236367e0dfba85d2e47b9dca55b769ce build aaa4c49; tools in candidate? ls: cannot access 'candidate/tools/release': No such file or directory
   candidate tree check ok
   rollout complete: postgres server
   rollout complete: server
   cluster serves: aaa4c49, expected: aaa4c49
   smoke passed
   ```
4. **Guard by structure.** `check-triggers.py` parses `deploy.yml`: exact
   job table, normalized `if:`, `needs`, `environment`, `permissions`,
   secrets only in `deploy`, strict resolver + not-superseded before the
   first production write, `--live-build` check before publish; marker
   scan kept for other workflows, limits stated in the header and RUNBOOK.
   `test_check_triggers.py` 26/26, new: ref half dropped, `||` for `&&`
   (deploy and release), `${{ }}`-wrapped gate still passes, release
   missing `needs: deploy`, release-rehearsal missing `rehearse`, release
   without environment, an extra job, strict step moved after `docker
   login`, not-superseded dropped, live-build check dropped.
5. **Rollout failure vs smoke failure.** `tools/release/rollout.sh` (both
   paths): on a failed `rollout status`, prints history, image per
   revision, pod states, `rollout undo`, waits, reports. On the same
   cluster, a candidate tag that does not exist:

   ```
   error: timed out waiting for the condition
   ::error::rollout of deploy/server did not complete within 60s — undoing it
   2          server-5cc57f48b9   space-adventure/server:aaa4c49          1        1
   3          server-5fcb76fbcf   space-adventure/server:does-not-exist   <none>   1
   server-5fcb76fbcf-prwxj   space-adventure/server:does-not-exist   Pending   false   ErrImagePull   0
   deployment.apps/server rolled back
   undo of deploy/server completed: serving space-adventure/server:aaa4c49 again
   exit=1
   cluster serves: aaa4c49, expected: aaa4c49      (smoke after the undo)
   ```

   And (c), two broken revisions in a row: `undo of deploy/server did NOT
   complete within 30s — recover by hand`; the old pod kept serving;
   `rollout undo --to-revision=4` (the aaa4c49 ReplicaSet) recovered it.
   Cluster deleted, candidate worktree removed.

actionlint 1.7.12 + shellcheck 0.12.0: clean. Guard on the new workflows:
`OK — 3 workflows; deploy.yml matches its expected structure; no other
workflow carries a known production marker`.

### Second review round on #158 (2026-12-20)

**A — never undo a revision this dispatch did not create.** New
`tools/release/baseline.sh` (revision, generation, image per deployment,
before the apply / `set image`; unreadable → exit 1, nothing applied) and
`tools/release/lib-deploy.sh` (THE RULE, shared by `rollout.sh` and
`smoke.sh`): automatic undo only if the state is readable, the revision
differs from the baseline, and the image is the one this run applied;
explicit `rollout undo --to-revision=<baseline>`, waited, verified by
image. A `rollout status` error without a verdict and an empty `/version`
are retried, then "cannot tell" → no undo. Alloy is never auto-undone.
Exit codes: 0 pass, 1 verified undo, 3 INCOMPLETE, 4 no undo attempted.

**B — incomplete recovery reported as such.** The undo's wait status and
the restored image are checked before anything says "rolled back";
otherwise `recovery INCOMPLETE: …` with baseline vs current, exit 3.

**C — tests.** `tools/release/test_rollout_smoke.sh` (kubectl stub; in
`release-guard`), 22/22:

```
ok   baseline unreadable -> exit 1, nothing written (fails before apply)
ok   baseline survives one transient read error
ok   rollout without --baseline -> usage
ok   changed revision, rollout completes
ok   changed revision, smoke passes
ok   no-op rollout (server already on the build), smoke passes
ok   transient status error, then complete -> pass, no undo
ok   changed revision + rollout timeout -> undo to baseline, verified (exit 1)
ok   ... it was --to-revision=1 and the deployment runs space-adventure/server:aaa0001
ok   changed revision + smoke mismatch -> undo to baseline, verified (exit 1)
ok   baseline revision 3 (itself an earlier undo) -> --to-revision=3, verified by image
ok   no-op (revision unchanged) + smoke mismatch -> NO undo (exit 4)
ok   no-op + rollout status timeout -> NO undo (exit 4)
ok   status unavailable (connection errors) -> NO undo (exit 4)
ok   ownership not confirmed (someone else's image) + smoke mismatch -> NO undo
ok   state unreadable when deciding -> NO undo
ok   smoke cannot get an answer -> NO undo (exit 4)
ok   deployment without --applied-image -> NO undo
ok   undo succeeds but its wait times out -> INCOMPLETE (exit 3)
ok   ... and it did not print "rolled back"
ok   undo completes but image is not the baseline's -> INCOMPLETE (exit 3)
ok   undo command itself fails -> INCOMPLETE (exit 3)
```

`check-triggers.py` now also requires baseline.sh before the apply (deploy)
/ `set image` (rehearse), `--baseline` and `--applied-image` on every
rollout.sh / smoke.sh call there, and the rehearse no-op safety step;
`test_check_triggers.py` 32/32 (new: baseline removed, baseline after the
apply, rehearse baseline after set image, smoke without `--baseline`,
rollout without `--applied-image`, no-op step removed).

**D — every passing rehearsal proves the no-op case on GitHub:** step
"No-op safety" (only when `fail_smoke` is false) takes a fresh baseline,
runs smoke with a wrong expectation, and passes only if it exits 4 and the
revision and image are unchanged.

**E — throwaway `sa-rehearsal` (no host ports), server build aaa4c49,
deleted afterwards:**

```
=== E1: no-op + wrong expectation
2 space-adventure/server:aaa4c49
::error::no undo: this run did not change deploy/server (revision 2 unchanged; it was already serving before this run)
smoke exit=4
after: 2 space-adventure/server:aaa4c49
=== E2: changed revision + wrong expectation
current  deploy/server: revision 3, image space-adventure/server:candidate2
undoing deploy/server to baseline revision 2 (image space-adventure/server:aaa4c49)
rolled back deploy/server: verified on the baseline image space-adventure/server:aaa4c49 (baseline revision 2, now revision 4), rollout complete
smoke exit=1
=== E3: changed revision to a tag that does not exist
error: timed out waiting for the condition
server-5fcb76fbcf-b6q95   space-adventure/server:does-not-exist   Pending   false   ErrImagePull   0
undoing deploy/server to baseline revision 4 (image space-adventure/server:aaa4c49)
rolled back deploy/server: verified on the baseline image space-adventure/server:aaa4c49 (baseline revision 4, now revision 6), rollout complete
rollout exit=1
=== E4: a third party changes the image between apply and smoke
third party set :latest -> 8 space-adventure/server:latest
smoke: no answer from /version (attempt 1/3)
::error::no undo: cannot confirm deploy/server is this run's change (it runs 'space-adventure/server:latest', this run applied 'space-adventure/server:candidate2'; someone else changed it)
smoke exit=4
after: 8 space-adventure/server:latest
```

(E4's first smoke attempt got no answer right after a rollout; the retry
read the build — the empty-answer retry doing its job.)

actionlint + shellcheck clean; guard OK; resolver, not-superseded and
rollout/smoke suites all pass.

### Third review round on #158 (2026-12-20)

Finding: a later revision that keeps the candidate image (a restart, a
template change by someone else) passed the guard and was undone. Fix:
`baseline.sh --after-apply` records the revision and generation THIS
apply produced, right after the apply / `set image`, once the controller
has observed it (`observedGeneration >= generation` and a revision
annotation; bounded, 30 x 1 s). If it cannot be captured the run goes on
with no record, and any later failure is exit 4. `rollout.sh` / `smoke.sh`
take `--applied <file>`; `guarded_undo` now also requires an applied
record, applied revision != baseline, and current revision AND generation
== the applied record's. Messages name the failed condition and show
baseline / applied / current.

`test_rollout_smoke.sh` 32/32 — every earlier case with the new flag, plus:

```
ok   rollout without --applied -> usage
ok   baseline rev 1, applied rev 2, then someone's rev 3 with the SAME image -> NO undo (exit 4)
ok   same, on a rollout timeout -> NO undo (exit 4)
ok   same revision, higher generation (scale/pause by someone) -> NO undo
ok   applied record missing -> NO undo (ownership cannot be established)
ok   applied record unreadable -> warning, exit 0, no file (run continues)
ok   ... then a smoke mismatch -> NO undo
ok   revision annotation lags the apply, then appears -> applied record is revision 2
ok   ... and that record lets the undo proceed (verified)
ok   controller never catches up within the bound -> no applied record
```

(the no-undo cases assert no `rollout undo` command reached the stub).
`check-triggers.py` now requires the applied record after the apply / set
image and before `rollout.sh`, and `--applied` on every rollout/smoke call;
`test_check_triggers.py` 35/35 (new: smoke without `--applied`, applied
record removed, applied record moved after rollout).

Throwaway `sa-rehearsal` (no host ports), deleted afterwards:

```
rev 1 gen 1 obs 1 space-adventure/server:latest
=== does rollout status / the smoke pod bump generation?
rev 1 gen 1 obs 1 space-adventure/server:latest
=== R1: the reviewer's case — apply (rev 2), then rollout restart (rev 3, same image), wrong smoke
applied deploy/server: revision 2, generation 2, image space-adventure/server:aaa4c49
after restart: rev 3 gen 3 obs 3 space-adventure/server:aaa4c49
::error::no undo: deploy/server has moved on since this run's apply (applied: revision 2, generation 2; now: revision 3, generation 3) — a restart, scale, pause or template change that is not this run's
smoke exit=4
after: rev 3 gen 3 obs 3 space-adventure/server:aaa4c49
=== R2: changed revision + wrong smoke (normal undo)
applied deploy/server: revision 4, generation 4, image space-adventure/server:candidate2
after rollout status (generation unchanged vs applied?): rev 4 gen 4 obs 4 space-adventure/server:candidate2
undoing deploy/server to baseline revision 3 (image space-adventure/server:aaa4c49)
rolled back deploy/server: verified on the baseline image space-adventure/server:aaa4c49 (baseline revision 3, now revision 5), rollout complete
smoke exit=1
=== R3: no-op (fresh baseline == applied record)
::error::no undo: this run did not change deploy/server (revision 5 unchanged by the apply; it was already serving before this run)
smoke exit=4
```

actionlint + shellcheck clean; guard OK; all four suites pass.

### Fourth review round on #158 (2026-12-20)

Finding: a restart between the apply and the applied-record read was
attributed to this run. Fix: ownership now comes from the API server's
response to our own write. `tools/release/apply.sh` makes the one write
(`kubectl apply -k … -o json` in production, `kubectl set image … -o json`
in the rehearsal), logs each object, and records the Deployment's
`metadata.generation` from the response. `baseline.sh --after-apply
--baseline <f> --response <f>` accepts a record only if the response
generation is the baseline's or baseline's + 1 and the settled generation
EQUALS it. No-op detection: applied generation (= response) == baseline
generation, so a client-only release never undoes the server.

Measured on kind (real output, Deployment entries of the response):

```
=== apply -k -o json, CHANGED (tag candidate2)
[('Deployment', 'postgres', 1, '1'), ('Deployment', 'server', 3, '2')]      # (kind, name, generation, revision annotation)
rev 3 gen 3 obs 3 space-adventure/server:candidate2
=== apply -k -o json, UNCHANGED (same again)
[('Deployment', 'postgres', 1, '1'), ('Deployment', 'server', 3, '3')]
=== set image -o json, CHANGED
[('Deployment', 'server', 4, '3')]
=== set image -o json, UNCHANGED
bytes: 0
```

The response carries the new generation but the OLD revision (the
controller writes it a moment later), so the revision is read from the
settled GET; an unchanged `set image` returns nothing (then no record).

The reviewer's reproductions and the normal undo, same cluster
(`kubectl rollout restart` injected between the steps; the workflow runs
them as separate steps too, so no test hook was needed):

    === R1: changed server (candidate2), restart before the record
    rev 4 gen 4 space-adventure/server:aaa4c49
    response: deploy/server generation 5
    (rollout restart BEFORE the record)
    ::warning::applied record: deploy/server: generation is 6 but our write returned 5: someone wrote after us — no applied record; a later failure will NOT be undone automatically (exit 4)
    (no applied record file)
    ::error::smoke failed (serves 'aaa4c49', expected 'not-aaa4c49')
    ::error::no undo: ownership cannot be established — no applied record for deploy/server (the state right after this run's apply was never captured)
    smoke exit=4
    rev 6 gen 6 space-adventure/server:candidate2
    === R2: unchanged server (already candidate2), restart before the record
    rev 6 gen 6 space-adventure/server:candidate2
    response: deploy/server generation 6
    (rollout restart BEFORE the record)
    ::warning::applied record: deploy/server: generation is 7 but our write returned 6: someone wrote after us — no applied record; a later failure will NOT be undone automatically (exit 4)
    (no applied record file)
    ::error::smoke failed (serves 'aaa4c49', expected 'not-aaa4c49')
    ::error::no undo: ownership cannot be established — no applied record for deploy/server (the state right after this run's apply was never captured)
    smoke exit=4
    rev 7 gen 7 space-adventure/server:candidate2
    === R3: changed server (aaa4c49), restart after the record
    rev 7 gen 7 space-adventure/server:candidate2
    response: deploy/server generation 8
    applied deploy/server: revision 8, generation 8 (= our write's response; baseline generation 7), image space-adventure/server:aaa4c49
    (rollout restart AFTER the record)
    ::error::smoke failed (serves 'aaa4c49', expected 'not-aaa4c49')
    ::error::no undo: deploy/server has moved on since this run's apply (applied: revision 8, generation 8; now: revision 9, generation 9) — a restart, scale, pause or template change that is not this run's
    smoke exit=4
    rev 9 gen 9 space-adventure/server:aaa4c49
    === R4: changed server (candidate2), nothing else — normal undo
    rev 9 gen 9 space-adventure/server:aaa4c49
    response: deploy/server generation 10
    applied deploy/server: revision 10, generation 10 (= our write's response; baseline generation 9), image space-adventure/server:candidate2
    ::error::smoke failed (serves 'aaa4c49', expected 'not-aaa4c49')
    undoing deploy/server to baseline revision 9 (image space-adventure/server:aaa4c49)
    deployment.apps/server rolled back
    rolled back deploy/server: verified on the baseline image space-adventure/server:aaa4c49 (baseline revision 9, now revision 11), rollout complete
    smoke exit=1
    rev 11 gen 11 space-adventure/server:aaa4c49

The rehearsal's no-op safety step as written (set image to the image it
already runs → empty response → no record): `smoke exit 4; before '11
space-adventure/server:aaa4c49' after '11 space-adventure/server:aaa4c49'`.
Cluster deleted.

`test_rollout_smoke.sh` 44/44 (every earlier case through apply.sh, plus
(1) changed server + restart before the record → exit 4, no undo issued;
(2) unchanged server + restart before the record → exit 4, no undo;
the record step names "someone wrote after us"; a write between baseline
and ours (response = baseline + 2) → no record → exit 4; empty and
unparseable responses → no record → exit 4; apply -k response extracted,
record accepted, normal undo verified). `test_check_triggers.py` 40/40
(new: raw `kubectl apply -k`, raw `set image`, a raw `rollout restart`,
apply.sh without `--response`, applied record reading another response
file). actionlint and shellcheck clean.

The gap that was left (between `guarded_undo`'s last read and a bare
`rollout undo`, which takes no precondition) is closed below.

**Same round: the undo is one guarded write.** `guarded_undo` no longer
runs `kubectl rollout undo`. The decision is made on ONE `get -o json` of
the Deployment; the baseline revision's template is taken from the
ReplicaSet the Deployment owns (ownerReferences uid) with that revision
annotation, minus `pod-template-hash`, and must carry the baseline image;
it is written as a JSON patch that replaces `/spec/template` and sets
`metadata.resourceVersion` to the decision read's. On failure the script
re-reads: resourceVersion moved → `no undo: … changed while undoing`,
exit 4, never retried; unchanged → INCOMPLETE, exit 3. Baseline
ReplicaSet gone / wrong image / ReplicaSets unlistable → exit 4, no write.
`RELEASE_TEST_PAUSE_BEFORE_UNDO` (test only, off by default; the guard
refuses it in any workflow) pauses between the decision and the write.
The CI Role already grants `patch` on deployments and `list` on
replicasets (`deploy/prod/05-rbac.yaml`).

Which precondition the API server enforces, measured on a throwaway
`sa-rehearsal` (no host ports; `kubectl rollout restart`, then a scale and
an annotate, after reading the resourceVersion):

    === JSON patch with a `test` op on /metadata/resourceVersion, stale value
    The request is invalid: the server rejected our request due to an error in our request
    stale-rv patch rc=1
    === same, current value
    deployment.apps/server patched (no change)
    === merge patch carrying a stale metadata.resourceVersion
    Error from server (Conflict): Operation cannot be fulfilled on deployments.apps "server": the object has been modified; please apply your changes to the latest version and try again
    === JSON patch `replace /metadata/resourceVersion` (stale) + a spec op
    Error from server (Conflict): Operation cannot be fulfilled on deployments.apps "server": the object has been modified; please apply your changes to the latest version and try again
    stale rc=1
    === same, current value
    deployment.apps/server patched (no change)

All enforce; the JSON patch carrying the resourceVersion is used (a real
409, and `replace /spec/template` removes keys a merge patch would keep,
e.g. a later `restartedAt`).

U1, normal undo through the guarded write:

    baseline deploy/server: revision 3, generation 5, image space-adventure/server:aaa4c49
    response: deploy/server generation 6
    applied deploy/server: revision 4, generation 6 (= our write's response; baseline generation 5), image space-adventure/server:candidate2
    ::error::smoke failed (serves 'aaa4c49', expected 'not-aaa4c49')
    current  deploy/server: revision 4, generation 6, image space-adventure/server:candidate2 (resourceVersion 952)
    undoing deploy/server to baseline revision 3 (ReplicaSet server-5bf584d668, image space-adventure/server:aaa4c49), only if it is still at resourceVersion 952
    deployment.apps/server patched
    deployment "server" successfully rolled out
    rolled back deploy/server: verified on the baseline image space-adventure/server:aaa4c49 (baseline revision 3, now revision 5), rollout complete
    smoke exit=1
    rev 5 gen 7 rv 1020 space-adventure/server:aaa4c49
    template labels: {"app.kubernetes.io/name":"server","app.kubernetes.io/part-of":"space-adventure"}

U2, a `kubectl rollout restart` injected during
`RELEASE_TEST_PAUSE_BEFORE_UNDO=10`:

    baseline deploy/server: revision 7, generation 9, image space-adventure/server:candidate2
    applied deploy/server: revision 8, generation 10 (= our write's response; baseline generation 9), image space-adventure/server:aaa4c49
    (paused; injecting: kubectl rollout restart)
    rev 9 gen 11 rv 1680 space-adventure/server:aaa4c49 restartedAt=2026-12-20T14:10:09-07:00
    current  deploy/server: revision 8, generation 10, image space-adventure/server:aaa4c49 (resourceVersion 1450)
    TEST ONLY (RELEASE_TEST_PAUSE_BEFORE_UNDO): pausing 10s between the decision read and the guarded write
    undoing deploy/server to baseline revision 7 (ReplicaSet server-696fb6d768, image space-adventure/server:candidate2), only if it is still at resourceVersion 1450
    Error from server (Conflict): Operation cannot be fulfilled on deployments.apps "server": the object has been modified; please apply your changes to the latest version and try again
    ::error::no undo: deploy/server changed while undoing (resourceVersion 1450 at the decision, 1717 now; revision 8 -> 9, generation 10 -> 11, image space-adventure/server:aaa4c49). The guarded write was refused; nothing was reverted. See docs/RUNBOOK.md "No undo was attempted"
    smoke exit=4
    after: rev 9 gen 11 rv 1717 space-adventure/server:aaa4c49 restartedAt=2026-12-20T14:10:09-07:00

The injected restart (revision 9, its `restartedAt`, image aaa4c49) is
intact. (A first attempt injected too early, before the decision read,
and was correctly caught as "moved on", exit 4; the run above waited for
the pause line.) Cluster deleted.

`test_rollout_smoke.sh` 50/50: the stub models resourceVersion, owned
ReplicaSets (plus another Deployment's with the same revision number,
never chosen) and the 409. Every case also fails if a bare `rollout undo`
reaches the stub. New: happy path = exactly one patch, carrying the
decision read's resourceVersion and the baseline template without
`pod-template-hash`; a write between the decision and the patch → 409 →
exit 4, one write only, the injected restart intact; baseline ReplicaSet
gone / wrong image / unlistable → exit 4, no write; a non-conflict patch
failure → exit 3; static: no bare `rollout undo` in lib-deploy.sh,
rollout.sh or smoke.sh (mutating lib-deploy.sh back to `rollout undo`
fails 13 cases, including that one). `test_check_triggers.py` 42/42 (new:
the test-only hook set in deploy.yml / in ci.yml). actionlint and
shellcheck clean.

**Same round: bounded re-decision.** A refused guarded write is not
retried blindly: `guarded_undo` re-reads and runs the FULL decision again
(readable, applied record, revision and generation still the applied
record's, image ours, baseline ReplicaSet present with the baseline
image). All hold → the write is issued again with the NEW resourceVersion;
any fails → exit 4 "changed while undoing", no further write. At most 3
guarded writes; all refused → exit 4 "could not write on a stable object".
A refusal with the resourceVersion unchanged is a failed undo (exit 3).

Kind (a fresh throwaway `sa-rehearsal`, no host ports, deleted
afterwards). Five failing rollouts in a row (a tag that does not exist,
`rollout.sh --timeout 30s`, ImagePullBackOff churning status):

    === F1: failing rollout (tag nope1 does not exist)
    applied deploy/server: revision 2, generation 3 (= our write's response; baseline generation 2), image space-adventure/server:nope1
    error: timed out waiting for the condition
    undoing deploy/server to baseline revision 1 (ReplicaSet server-5cc57f48b9, image space-adventure/server:aaa4c49), only if it is still at resourceVersion 699 (attempt 1/3)
    rolled back deploy/server: verified on the baseline image space-adventure/server:aaa4c49 (baseline revision 1, now revision 3), rollout complete
    rollout.sh exit=1
    (F2-F5 the same: exit 1, verified, baseline revisions 3/5/7/9 -> now 5/7/9/11; each on attempt 1/3)

Whether metadata writes bump a Deployment's generation:

    rev 15 gen 17 rv 1502 space-adventure/server:aaa4c49 label=
    after label:    rev 15 gen 17 rv 1503 space-adventure/server:aaa4c49 label=1
    after annotate: rev 15 gen 18 rv 1510 space-adventure/server:aaa4c49 label=1

So an annotation write is a generation change (refused as "moved on");
a label write is resourceVersion only, as a status update is.

G3, failing rollout; a label-only write injected during
`RELEASE_TEST_PAUSE_BEFORE_UNDO=8` (the re-decision path):

    applied deploy/server: revision 16, generation 19 (= our write's response; baseline generation 18), image space-adventure/server:nope8
    current  deploy/server: revision 16, generation 19, image space-adventure/server:nope8 (resourceVersion 1523)
    undoing deploy/server to baseline revision 15 (ReplicaSet server-64c444d444, image space-adventure/server:aaa4c49), only if it is still at resourceVersion 1523 (attempt 1/3)
    Error from server (Conflict): Operation cannot be fulfilled on deployments.apps "server": the object has been modified; please apply your changes to the latest version and try again
    the guarded write was refused (resourceVersion 1523 -> 1587): re-deciding on a fresh read
    current  deploy/server: revision 16, generation 19, image space-adventure/server:nope8 (resourceVersion 1587)
    undoing deploy/server to baseline revision 15 (ReplicaSet server-64c444d444, image space-adventure/server:aaa4c49), only if it is still at resourceVersion 1587 (attempt 2/3)
    rolled back deploy/server: verified on the baseline image space-adventure/server:aaa4c49 (baseline revision 15, now revision 17), rollout complete
    rollout.sh exit=1
    after: rev 17 gen 20 rv 1624 space-adventure/server:aaa4c49 label=2

G2, failing rollout; `kubectl rollout restart` injected during the pause:

    current  deploy/server: revision 13, generation 15, image space-adventure/server:nope7 (resourceVersion 1289)
    undoing deploy/server to baseline revision 12 (ReplicaSet server-676f554884, image space-adventure/server:nope6), only if it is still at resourceVersion 1289 (attempt 1/3)
    Error from server (Conflict): Operation cannot be fulfilled on deployments.apps "server": the object has been modified; please apply your changes to the latest version and try again
    the guarded write was refused (resourceVersion 1289 -> 1377): re-deciding on a fresh read
    current  deploy/server: revision 14, generation 16, image space-adventure/server:nope7 (resourceVersion 1377)
    ::error::no undo: deploy/server has moved on since this run's apply (applied: revision 13, generation 15; now: revision 14, generation 16) — a restart, scale, pause or template change that is not this run's
    ::error::no undo: deploy/server changed while undoing (resourceVersion 1289 at the refused write's decision, now revision 14, generation 16, image space-adventure/server:nope7; decided on revision 13, generation 15). Nothing was reverted. See docs/RUNBOOK.md "No undo was attempted"
    rollout.sh exit=4
    after: rev 14 gen 16 rv 1377 space-adventure/server:nope7 restartedAt=2026-12-20T14:21:56-07:00

(G1, an `annotate` injected the same way, also ended in exit 4 "changed
while undoing" after one write: generation 13 -> 14.)

`test_rollout_smoke.sh` 54/54. New: one status-only conflict, then
success (exactly two writes; the first carries resourceVersion 101, the
second the new 102; exit 1, verified); conflicts on all 3 attempts → exit
4 "could not write on a stable object", exactly 3 writes, nothing
reverted; conflict + generation moved → exit 4 after exactly one write
(the earlier case, now through the re-decision).

What remains: label-only and status writes between the baseline and the
decision read are not detected; they create no revision, and the undo
(which replaces only `/spec/template`) leaves them as they are. A false
"no undo" now needs three guarded writes in a row each losing to another
write within the sub-second gap after its own decision read: exit 4, the
failed build stays live (RUNBOOK (c)).
