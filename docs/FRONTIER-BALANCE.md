# Measuring the supply war — the harness (#547)

How milestones M0 to M3 of [the master plan](visual/frontier/SUPPLY-WAR-MASTER-OPUS.md) are run and
read. The rules are in [FRONTIER-WAR.md](FRONTIER-WAR.md). Results go into the pull requests, not here.

## Commands

From the root. No server, no database, no player: the war alone, on the shipped graph and `war.json`.

```sh
# The three relays, each alone and all in one world: the ledgers of the corridor plans (CI runs it)
(cd server && go test ./internal/war -run '^(TestSupplyCorridors|TestCrossings)$' -count=1 -v)

# A day without players, seeds 0 to 5, steps of 5 s (CI runs it), about 10 s
(cd server && go test ./internal/war -run '^TestFrontierBalance$' -count=1 -v)

# The whole matrix, with every trace and the scorecard in a folder outside git, about 6 MB a day
(cd server && SA_BALANCE_SEEDS=0-29 SA_BALANCE_OUT=/some/folder \
  go test ./internal/war -run '^TestFrontierBalance$' -count=1 -v)
```

| Variable | |
|---|---|
| `SA_BALANCE_SEEDS` | `0-29`, `4` or `1,7`. Without it `0-5` |
| `SA_BALANCE_OUT` | the folder for `trace-<run>-<seed>.csv` and `scorecard-<run>.csv`. Without it nothing is written |

**The same command gives the same numbers.** The test prints a `trace` digest of each run, over every row
of it; two builds with the same digest played the same day. The first seed is run twice each time.

## What fails

- A case that comes from nowhere or goes nowhere: in the whole world by more than 0.001, in one store by more
  than 1e-7. The test does the work of every place again on a copy, and then a truck, a capture or the shuttle has to
  explain each difference that is left. It names the run, the seed, the second and the last row that was right.
- A truck on a way that is not its faction's or not for trucks, two sent within a minute, more than six on the road.
- A capital, town, camp or depot that changes hands without a player (C307).

It does **not** fail for a bad balance: it prints the scorecard, and somebody reads it.

## The trace

A row for each thing that happened, in the order of `seq`, and a `snapshot` row for each place every simulated
minute. Stocks are in cases, after the step in which it happened. A step is 5 s, a corridor's 1 s: times are no finer.

| Column | |
|---|---|
| `run`, `seed`, `seq`, `seconds` | which run, the order in it, and the simulated time |
| `event`, `reason` | the table below |
| `faction` | who did it; in a snapshot the owner |
| `site`, `owner`, `cut`, `raw`, `supply`, `holds_raw`, `holds_supply` | the place it is about, as it is now |
| `job`, `good`, `cases` | the truck and its load; `good` is `squad` for people who go to attack |
| `moved` | cases that went in, out or away with this row |
| `way`, `leg`, `at` | places of its way, which leg it is on, metres from the start of that leg |
| `near` | a player is near, and the server drives it |

| Event | Reason | |
|---|---|---|
| `sent` | `short`, `raw to town`, `raw to capital` | the cases are out of the store and in the truck, which loads |
| `left` | `loaded` | 45 s later |
| `passed` | | it is on the next leg. It leaves nothing there |
| `rerouted` | `way lost` | |
| `delivered` | | `moved` is what there was room for |
| `lost` | `overflow` | the rest of a delivery; belongs to the `delivered` row before it |
| | `attacked` | far from everybody, by chance |
| | `hostile`, `no way` | the place was somebody else's; no place would take it |
| `attack`, `repelled`, `void` | | a squad leaves; the garrison holds; there is nothing to take any more |
| `taken` | `from <owner>` | `moved` is what the capture costs, apart from any load |
| `state`, `cut`, `connected` | `supplied to short` … | |
| `shuttled` | | raw that went home |

## The scorecard

`scorecard-<run>.csv` has a line for each measure of each faction and place: `value` of `of`, apart for the first hour
and for hours 2 to 24. The test prints the same as tables: the mean of the seeds, then the lowest and highest.
A seed is one observation; minutes and trucks are not. `none` is a share of nothing.

- *Held* is time as owner, of all the time. *Short or out*, *out* and *cut* are of the time a place was held.
- *Accepted* is of loads that have ended. What is still on the road stands apart.
- *Attacks won* counts squads when they arrive.

## A sample

The start of `go test -run '^TestFrontierBalance$' -v` at 3608efdb:

```
seed 0: trace 4d560f6c8c6db35f, 63590 rows
…
hours 2-24, 6 seeds: mean (lowest to highest)
| | compact | league | assembly |
|---|---|---|---|
| places at the end | 14.7 (14.0 to 15.0) | 12.3 (12.0 to 13.0) | 15.0 (15.0 to 15.0) |
| outposts and crossings held, of time % | 36.0 (32.2 to 37.8) | 22.0 (19.9 to 26.1) | 37.6 (37.2 to 37.7) |
| of these short or out % | 0.3 (0.2 to 0.4) | 0.2 (0.2 to 0.3) | 0.5 (0.4 to 0.7) |
| supply sent, cases | 5763.3 (3220.0 to 7720.0) | 1583.3 (1360.0 to 1880.0) | 4723.3 (4000.0 to 5840.0) |
| cases accepted, of loads ended % | 94.8 (93.3 to 96.7) | 92.5 (90.2 to 94.7) | 93.6 (91.5 to 95.7) |
| attacks won | 2.7 (2.0 to 3.0) | 1.3 (1.0 to 2.0) | 4.0 (4.0 to 4.0) |
```

## What it cannot say

It has no buildings, no turns and no people: the length of a way is 1.1 times the great circle. Whether a counter can be
reached, how long a drive takes and how a fight goes is for the tour (`SA_TOUR=1`), `test/t72` and players.
