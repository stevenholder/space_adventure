# Runbook — the pandas cluster

Production operations for the real deployment (ROADMAP Phase 6). The kind
stack has its own story (`make up` / `make down`); nothing here touches it.

Context: `kubectl --context default`, namespace `space-adventure`.

## Deploy and release (manual, #152)

**Merging to `main` deploys nothing and publishes nothing.** A push, a
merge, a CI completion, a CI re-run and a tag never touch production. A
release is one deliberate act by a maintainer: dispatching
`.github/workflows/deploy.yml` from `main`, naming a tested CI run and
confirming its exact commit. `tools/release/check-triggers.py` (the
`release-guard` job of every CI run) checks `deploy.yml` by structure
(trigger, the exact job set, each job's `if:`, `needs`, environment and
permissions, and the order of the safety steps) and scans every other
workflow for known production markers (`TS_OAUTH_*`, the tailscale
action, `deploy/prod`, `gh release create`, release API writes, registry
pushes). **Its limit:** the marker scan recognises known markers only; it
cannot prove an arbitrary new script or action elsewhere does not reach
production. The real boundary is the `production` environment once the
tailnet secrets live only there (below).

**Production is several deployments** (SERVER-MESH "In production"): the gateway,
called `server`, a host for each place, `sector-<place>`, and the account site,
`sector-site`. A release changes and
undoes them together. **Never undo, scale or restart `server` by hand across the
line between the single host and the mesh**: the two may not run at once. Use
`tools/release/hosts.sh`, or release an older candidate; both keep the order.

### 1. Pick the candidate

A candidate is a **successful `ci` run of a push to `main`** and the exact
40-character commit it tested:

```sh
gh run list --workflow ci --branch main --event push --status success --limit 5 \
  --json databaseId,headSha,displayTitle,createdAt \
  --jq '.[] | [.databaseId, .headSha, .createdAt, .displayTitle] | @tsv'
tools/release/resolve-candidate.sh <run_id> <sha>    # the same check the workflow runs; read-only
```

`resolve-candidate.sh` accepts only a run in this repository, of workflow
`ci`, event `push`, branch `main`, completed with success, whose
`head_sha` is the sha you typed (no short shas, no branch names), where the
sha is `main` or an ancestor of it, and whose `client-linux` and
`client-windows` artifacts exist and are unexpired, and which is not older
than **66ccf37** (2026-09-30), the oldest revision this path supports
(its `deploy/prod` carries Alloy, which the deploy waits on, and its CI
exports Windows). Anything else is rejected with the rule that failed,
before anything is written anywhere.

The release tooling (`tools/release/*`) always runs from the workflow's
own revision -- the workspace root, `github.sha` of the dispatch -- and the
candidate is checked out separately into `candidate/`, which supplies the
image build context, `deploy/prod` (or `deploy/manifests`) and the server
build id. So a candidate older than the tooling, e.g. any commit from
before #158, is releasable.
A docs-only commit on `main` has no `ci` run (paths-ignore on push) and so is never a
candidate: release the last code commit; nothing a player runs changed.

`run_id` and `sha` may both be left out (in the Actions "Run workflow"
form: left blank): the candidate is then the newest successful `ci` run
of the dispatched branch, judged by the same rules. Name both to pick an
older commit; naming only one is refused.

### 2. Rehearse (optional, always safe)

```sh
gh workflow run deploy.yml --ref main -f run_id=<run_id> -f sha=<sha> -f target=rehearsal
gh workflow run deploy.yml --ref main -f run_id=<run_id> -f sha=<sha> -f target=rehearsal -f fail_smoke=true
```

A rehearsal runs the same candidate resolution, image build (same
BUILD_ID, from `candidate/`), `tools/release/rollout.sh`,
`tools/release/smoke.sh` and `tools/release/pack.sh` as production, against a kind cluster created inside the runner
(`sa-rehearsal`, no host ports). It holds only the default `GITHUB_TOKEN`
with read scopes: no tailnet, no registry push, no tag, no release. The
packed files and notes are uploaded as the run's artifact
`rehearsal-release-<tag>` and the summary shows what would have been
published. `fail_smoke=true` makes the smoke expect a wrong build: the run
must show the verified undo (`rolled back deploy/server: verified on the
baseline image …`), fail, and skip `release-rehearsal`. Every passing
rehearsal also runs the **no-op safety** step: a fresh baseline of the
already-rolled server (and an applied record equal to it: nothing was
applied), a smoke with a wrong expectation against it, and the
assertion that it exits 4 (no undo attempted) with revision and image
unchanged -- the client-only-release case. A rehearsal may be dispatched from any branch
(that is how a workflow change is tested before merge); production may not.

**Rehearse a pull request before it merges.** A `ci` run of a PR from this
repository uploads the client exports too (3 days; fork PRs upload
nothing). Rehearse it from the PR's branch:

```sh
gh run list --workflow ci --branch <branch> --event pull_request --status success --limit 1 \
  --json databaseId,headSha --jq '.[0] | [.databaseId, .headSha] | @tsv'
gh workflow run deploy.yml --ref <branch> -f run_id=<the PR's ci run> -f sha=<PR head sha> -f target=rehearsal
gh workflow run deploy.yml --ref <branch> -f run_id=<the PR's ci run> -f sha=<PR head sha> -f target=rehearsal -f fail_smoke=true
```

For `target=rehearsal` only, `prepare` calls the resolver with
`--rehearsal`: a `pull_request` run is accepted (any head branch, head
repository must be this one) and the on-`main` rule is skipped; every
other rule holds. The summary flags it **REHEARSAL-ONLY candidate (pull
request run)**. Two things differ from a main candidate: the sha is the
PR's head commit (what the API reports as the run's `head_sha`), and the
client exports were built from GitHub's merge of that head into `main`
(what a PR run builds), while the rehearsal's server image is built from
the head itself. Production never accepts such a candidate: `prepare`
resolves strictly for production, and the `deploy` job re-runs the
resolver without `--rehearsal` before anything else and refuses
`rehearsal_only=true` (`check-triggers.py` fails CI if either check goes).
A PR run from before the upload change has no exports, and re-running it
re-runs the old workflow: push a commit to the PR for a fresh run.

### 3. Release

```sh
gh workflow run deploy.yml --ref main -f run_id=<run_id> -f sha=<sha> -f target=production
gh run watch "$(gh run list --workflow deploy --limit 1 --json databaseId --jq '.[0].databaseId')"
```

- `prepare` refuses a dispatch from anything but `main`, resolves the
  candidate, computes the tag `vYYYY.MM.DD-<sha7>` and Velopack version
  `1.0.<deploy run number>`, refuses an existing tag (below), and writes the
  job summary: commit, subject, CI run link, server build id, the tag and
  version it will publish, what is **live now** (public `/version`) and the
  **latest published release**. Read it before approving.
- `pack` (before `deploy`, which needs it; #244): everything about the
  client that can fail, before the server changes. Checks that
  `RELEASE_TAG_TOKEN` is accepted (an expired token stops the run here),
  that the downloads bucket takes a test file and the public address serves
  it (`tools/release/downloads.sh check`, #527; the file is deleted again),
  the not-superseded check, packs the candidate run's exports (by
  artifact id) with Velopack, writes the notes bounded by the previous
  `v*` tag reachable from the sha, and keeps the files as the run's
  artifact `release-<tag>` (3 days), and as `update-list-<tag>` what `deploy`
  signs ("Signing the updates"). Publishes nothing. The approval
  prompt for `deploy` appears when this job is done, about two minutes in.
- `deploy` (**the approval**, environment `production`): before any write,
  re-resolves the candidate strictly, proves the key that signs the updates
  ("Signing the updates"; it signs after the smoke) and runs
  `tools/release/check-not-superseded.sh` (no release may already carry a
  Velopack version >= this run's). Then builds/pushes the image from
  `candidate/` (tag = server-subtree hash, skipped when it already
  exists), joins the tailnet, records the **baseline**
  (`tools/release/baseline.sh`: each deployment's revision, generation and
  image; unreadable = the job stops before applying), `kubectl apply -k
  candidate/deploy/prod`, then `tools/release/rollout.sh` (server, then
  Alloy) and `tools/release/smoke.sh` (`/version` must equal the build).
  On failure either undoes **only a change this run made** (Roll back,
  "The undo rule").
- `release` (no approval of its own, environment `production-release`):
  runs only after `deploy` succeeded. Downloads what `pack` kept, then --
  immediately before publishing -- the not-superseded check plus
  `--live-build`: the public
  `/version` must still serve this candidate. Then the downloads
  (`downloads.sh publish`: what launchers and the site read), and last the
  GitHub pre-release, tagged on the candidate.

**One approval (#232).** A production run waits once, before `deploy`;
`release` follows by itself when `deploy` succeeds. The cost, accepted: a
later "re-run failed jobs" of `release` alone publishes without asking.
Only someone with write access can start that, and the not-superseded and
`--live-build` checks still refuse a stale one.

**What players see (#257).** The old server stops before the new one starts
(`strategy: Recreate`), because two servers on one database overwrite each
other's saves. Players get a 30 s countdown (`SA_SHUTDOWN_NOTICE`), are saved
and disconnected, and their clients reconnect by themselves. On kind the game was
away for about 11 s; pulling a new image adds to that. **If the new server does
not start, nobody can play** until the undo has finished: up to 180 s for the
rollout check, then the previous build's start. `kubectl rollout undo` and
`rollout restart` go through the same warning. `terminationGracePeriodSeconds`
(60) must stay longer than the notice plus the final saves. The first release
that carries this still warns nobody: the server it stops predates the
countdown.

Every job uses the resolved sha for everything that is the candidate:
`candidate/`, the image tag, the client exports, the notes bounds and the
tag target. The workspace root (`github.sha`) is tooling only. If `main`
moves while a release is running, the release is still exactly the
candidate.

Releases are serialized (`concurrency: deploy-prod`, never cancelled in
progress). GitHub keeps one running and at most one **pending** run per
group: dispatching a third while one waits replaces the waiting one (it
shows cancelled and did nothing). Dispatch, watch, then dispatch the next.

### Protect the production environment (owner, repo settings)

The workflow names `environment: production`; GitHub creates it bare on
first use. In Settings → Environments → `production`, recommended:
required reviewers (the owner), deployment branches limited to `main`, and
move `TS_OAUTH_CLIENT_ID` / `TS_OAUTH_SECRET` from repository secrets to
this environment's secrets, so only an approved job dispatched from `main`
can join the tailnet even if a branch edits the workflow. The workflow's
own `github.ref == 'refs/heads/main'` gate is the first line; the
environment is the one a branch copy cannot remove. Delete the
repository-level copies of the two secrets once the environment has them:
until then, `check-triggers.py`'s marker scan is the only thing between
another workflow and the tailnet, and it only knows the markers it knows.
Only `deploy` runs in this environment, so required reviewers means one
approval per release (above).

Every workflow names its actions by full commit, with the version in a comment,
and `check-triggers.py` refuses a tag. To update one, look its new commit up
(`gh api repos/<owner>/<action>/commits/<tag> --jq .sha`) and change both.

`release` runs in a second environment, `production-release`: deployment
branches limited to `main`, **no** required reviewers, and four secrets:
the three `R2_*` ("Where the downloads live") and `RELEASE_TAG_TOKEN`. GitHub refuses (403 "Resource not accessible by
integration") to let `GITHUB_TOKEN` create a tag on a commit whose
workflow files differ from the head of `main`: a candidate `main` has
moved past, and every rollback. `RELEASE_TAG_TOKEN` is a fine-grained personal
access token for this repository only, with Contents: read and write and
Workflows: read and write; it expires, so renew it. Without it
the publish step falls back to `GITHUB_TOKEN` and works only while the
candidate's workflow files equal `main`'s.

### Tag collisions and re-releases

The tag is per sha per day. Releasing the same sha again the same day
(after a rollback, or to republish clients) is an explicit choice:
`-f rerelease=true` tags `vYYYY.MM.DD-<sha7>-r<run number>`. Without it,
`prepare` stops before deploying with "tag … already exists". The check
runs again just before publishing.

### Velopack versions

`1.0.<run number of the deploy workflow>`. The run number grows with every
dispatch of `deploy`, rehearsals included (they consume numbers; the gaps
are harmless), and a **re-run of the same run keeps its number**. That is
why a re-run can go stale: if run N fails and run N+1 then publishes, a
re-run of N would publish 1.0.N below 1.0.N+1 -- installed clients would
never take it -- after skipping its own rollout. `check-not-superseded.sh`
refuses that (below). Versions published before #152 used the same
counter (1.0.99 was the last automatic one).

`check-not-superseded.sh` reads the published versions from release
**asset names** (`SpaceAdventure-<version>-[linux-]{full,delta}.nupkg`),
across every release, prereleases included, and drafts where the token
can see them (the `release` job's write token can; the `deploy` job's read
token sees published releases and prereleases). Assets are what Velopack
publishes and clients update from; tags and titles carry no version. It
reads the feed at the downloads address too, and refuses a run that is
behind it. The run's own version there is no refusal: it is what a publish
leaves whose GitHub step failed. If the address does not answer, it refuses.

### Retry after a partial failure

**"Re-run failed jobs" is valid only while this run is still the newest
production attempt**: no later production run has published since, and
(for a `release` retry) the live server still serves this run's build. The
checks enforce it -- `deploy` and `release` both start with
`check-not-superseded.sh`, and `release` repeats it with `--live-build`
right before publishing -- and a refused retry says "superseded by <tag>"
or "the live server is <x>, not this candidate: dispatch again". **In
every other case dispatch again**: a fresh run gets a higher number, its
own rollout and smoke, and its own approval.

| Failed in | State | Do |
|---|---|---|
| `prepare` | nothing written | fix the cause (wrong sha, expired artifacts, tag exists) and dispatch again |
| `pack`, "The downloads bucket takes a file…" | nothing written; the server is unchanged | the message says which part: a missing secret, the token, or the custom domain ("Where the downloads live"). Fix it and "Re-run failed jobs" |
| `pack`, `sign: …` | nothing written; the server is unchanged | Azure's own words follow: an identity it does not know (the federated credential must name the environment `production-release`), a missing role, or an expired identity validation ("Signing the Windows build"). To release unsigned meanwhile, delete the five variables |
| `pack` (token check, not-superseded, pack, notes) | nothing written; the server is unchanged | fix the cause (renew `RELEASE_TAG_TOKEN`, a failed export download) and "Re-run failed jobs", or dispatch again |
| `deploy`, "The key that signs the updates…" | nothing written; the server is unchanged | `UPDATE_SIGNING_KEY` in the environment `production` is missing or not one that launchers know ("Signing the updates"). Fix it and "Re-run failed jobs" |
| `deploy` before apply (re-check, build, push, tailnet) | image may be pushed; cluster untouched | "Re-run failed jobs" (push is idempotent: an existing tag skips the build) — or dispatch again |
| `deploy` rollout / smoke, exit 1 | this run's change undone and verified; no release | investigate; **dispatch again** |
| `deploy` rollout / smoke, exit 4 | **no undo attempted** (no-op, unreadable, not ours); no release | Roll back, "No undo was attempted"; then dispatch again |
| `deploy` rollout / smoke, exit 3 | undo attempted, recovery **INCOMPLETE**; no release | Roll back, "Undo did not complete" first |
| `release` artifact download | production serves the new build; nothing published | "Re-run failed jobs" within 3 days (the artifact's life) if nothing newer was released and the build is still live (the check verifies both); else dispatch again |
| `release` not-superseded / live-build check | nothing published | **dispatch again** (the message names what superseded it) |
| `release`, "Publish the downloads" | production serves the new build; the feed is written after the packages, so players see the old release or the new one, never half of one | "Re-run failed jobs" within 3 days: files already there are skipped |
| `release` publish, HTTP 403 "Resource not accessible by integration" | nothing published; production serves the new build | the candidate's workflow files differ from `main`'s head and `RELEASE_TAG_TOKEN` is missing or expired ("Protect the production environment"): set it and "Re-run failed jobs", or dispatch the head of `main` |
| `release` GitHub publish | the downloads are public and players update; maybe a **draft** release with assets half-uploaded | `gh release view <tag>`; if incomplete, `gh release delete <tag> --yes` (and `git push --delete origin <tag>` if a tag exists), then "Re-run failed jobs" |

`gh run rerun <deploy run id> --failed` is the CLI form. Re-running uses the
workflow file of the original dispatch, keeps the run number, and re-asks
the `production` environment for approval when it re-runs `deploy`
(`release` alone re-runs without asking). A full re-run ("Re-run all jobs")
repeats `prepare`, so a release that did publish is refused by the tag
check and by the not-superseded check.

### Expired artifacts

CI keeps the client exports 14 days for main pushes (3 for pull requests). An expired candidate is rejected
("re-run CI for this commit to rebuild verified artifacts"). Rebuild them
from the same commit, then dispatch again with the **same** run id and sha:

```sh
gh run rerun <ci run id>      # within 30 days of the run; new attempt, same run id and head_sha
```

The new attempt re-runs the tests too, so the artifacts are verified
again. Past 30 days a run cannot be re-run: release a newer commit on main
instead (for a rollback, revert on main and release that). **Only re-run a
main `ci` run once #158 is merged**: before it, main's `deploy.yml`
follows every completed main CI run and would deploy and publish.

### By hand (bootstrap, or when Actions is down)

```sh
docker build -f Dockerfile.server --provenance=false \
  --build-arg BUILD_ID=$(git rev-parse --short HEAD:server) \
  -t ghcr.io/stevenholder/space_adventure/server:$(git rev-parse --short HEAD:server) .
docker push ghcr.io/stevenholder/space_adventure/server:$(git rev-parse --short HEAD:server)
tools/release/baseline.sh --context default --out /tmp/baseline.tsv server   # before the apply
# pin the tag in deploy/prod/kustomization.yaml first; apply.sh = apply -k -o json, keeping our write's generation
tools/release/apply.sh --context default --response /tmp/response.tsv --kustomize deploy/prod server
tools/release/baseline.sh --context default --after-apply --baseline /tmp/baseline.tsv \
  --response /tmp/response.tsv --out /tmp/applied.tsv server
tools/release/smoke.sh --context default --expect $(git rev-parse --short HEAD:server) \
  --baseline /tmp/baseline.tsv --applied /tmp/applied.tsv --applied-image ghcr.io/stevenholder/space_adventure/server:$(git rev-parse --short HEAD:server)
```

## Who may join

Since Phase 16 a server **with a store** seats only tokens that belong to
an account character; any other `hello` is closed `1008` and counted as
`space_adventure_join_refused_total` on `/metrics`. Two exceptions, for the machines:

- no `DATABASE_URL` (the bare dev server): nothing to log into, anyone
  is seated, every session ephemeral;
- New account characters start in orbital training. Use a matching station-capable
  client and persistent store. `SA_ORBITAL_TRAINING=0` opts new characters out for
  surface-only testing. It leaves existing checkpoints intact.
- `SA_GUESTS=1`: the kind overlay sets it so the harness fleet (which
  joins with made-up tokens) and `make godot-run` keep working.
- `SA_START=credits=3000,ammo.cell=120` (Phase 22): a character starts
  with nothing; the kind overlay seats everyone rich so the fleet and the
  rig can still buy. A bare server for a harness run wants the same.

Production sets neither. It sets no `SA_WORLD` either, so it loads Haven like
every other server.

If prod ever needs a guest for a test, port-
forward and run the test against kind instead; do not set `SA_GUESTS`
in `deploy/prod`.

## Verify what is running

```sh
curl -s http://192.168.1.163/version              # LAN, any node IP
curl -s https://api.sunwarddivide.com/version    # public, via Cloudflare
kubectl --context default -n space-adventure get pods,cluster
```

Both must equal `git rev-parse --short HEAD:server`. The public door is
Cloudflare-proxied DNS to the router: TLS ends at Cloudflare, clients dial
`wss://api.sunwarddivide.com/ws` (the packaged client:
`-serverUrl wss://api.sunwarddivide.com/ws`). Per-IP limits identify
public callers by CF-Connecting-IP — if the Cloudflare proxying is ever
turned off, that header disappears and the limits fall back to the
Traefik-appended X-Forwarded-For hop, which is then the router; check
gatekeeper.go before changing the edge.

## Releases

### Where the downloads live

Launchers and the site's download button read
`https://downloads.sunwarddivide.com` (#527): the Cloudflare R2 bucket
`sunward-releases` behind a custom domain. It holds, flat, what Velopack
publishes: the feeds `releases.{win,linux}.json`, the full and delta
packages, and the newest installers. `tools/release/downloads.sh` is the only thing that
writes there. It keeps the newest **5** releases (about 4 GB of the free
tier's 10; a default chosen, open to review); a client from before those
takes the full package instead of deltas.

For the transition every release goes to GitHub as well, because launchers
installed before #527 read only that. Once they have updated, the GitHub
step can go, and with it the fallbacks to GitHub in
`server/internal/web/download.go` and `tools/release/pack.sh`. A launcher
that never ran in between has to be installed again from the site.

Setting it up, once (owner):

1. Cloudflare dashboard, R2: create the bucket `sunward-releases`. In its
   settings connect the custom domain `downloads.sunwarddivide.com`, and
   leave the `r2.dev` address off.
2. R2, Manage API tokens: create a token with **Object Read & Write** on
   **that bucket only**.
3. Store its three values as secrets; each command asks for the value:

```sh
gh secret set R2_ENDPOINT --env production-release           # https://<account id>.r2.cloudflarestorage.com, no bucket name
gh secret set R2_ACCESS_KEY_ID --env production-release
gh secret set R2_SECRET_ACCESS_KEY --env production-release
```

A production release stops in `pack`, before the server changes, until all
of this works. A new token (the old one expired or leaked) is steps 2 and 3
again.

### Signing the Windows build

Azure Artifact Signing signs the launcher, the game, the updater and the
installer in `pack` (`tools/release/sign.py`, #539). The key stays at
Microsoft, and we store no secret: Azure trusts the identity GitHub gives the
`pack` job in the `production-release` environment, which only `main` may use.
While the five variables below are unset, a release goes out unsigned with a
warning. Once they are set, one that cannot be signed stops in `pack`, before
the server changes. A file that already carries a signature (Microsoft's .NET
files) keeps it. About 77 files are signed per release.

Setting it up, once (owner). An individual must live in the United States or
Canada; an organization, in one of the countries Microsoft lists. A free or
trial subscription is not accepted.

1. Azure portal: a pay-as-you-go subscription. Under it, Resource providers:
   register `Microsoft.CodeSigning`.
2. Create an **Artifact Signing Account** (Basic). Its region decides the
   endpoint (East US is `https://eus.codesigning.azure.net`; the quickstart
   lists the others).
3. On the account, Access control (IAM): give yourself **Artifact Signing
   Identity Verifier**. Then Identity validations: a new **Public** one, as an
   individual or an organization. The validated name is what Windows shows as
   the publisher. Microsoft says 1 to 30 business days.
4. Certificate profiles: create one of type **Public Trust** with that
   identity. Leave the street address off.
5. Microsoft Entra ID, App registrations: register an app (`sunward-release`).
   In it, Certificates & secrets, Federated credentials: add one for **GitHub
   Actions**, organization `stevenholder`, repository `space_adventure`,
   entity **Environment**, name `production-release`. Create no secret.
6. On the certificate profile, Access control (IAM): give that app **Artifact
   Signing Certificate Profile Signer**.
7. Tell the workflow; the ids are on the app's Overview page:

```sh
gh variable set AZURE_TENANT_ID --env production-release --body <Directory (tenant) ID>
gh variable set AZURE_CLIENT_ID --env production-release --body <Application (client) ID>
gh variable set SIGNING_ENDPOINT --env production-release --body https://eus.codesigning.azure.net
gh variable set SIGNING_ACCOUNT --env production-release --body <signing account name>
gh variable set SIGNING_PROFILE --env production-release --body <certificate profile name>
```

After the first signed release, look at an installed copy in PowerShell:
`Get-AuthenticodeSignature "$env:LOCALAPPDATA\SpaceAdventure\current\SpaceAdventure.exe"`
says `Valid` and names the publisher. SmartScreen goes on warning until enough
people have installed the game.

### Signing the updates

The launcher installs an update only if we signed it (#556,
`client/launcher/Signed.cs`). The hashes in the feed do not show that: they lie
beside the packages, so whoever can write to the bucket can change both. Nor
does Azure's signature, which the updater does not look at.

A release therefore has two small files, `SpaceAdventure-<version>-win.sig` and
`-linux.sig`: a list of its packages (full and delta: name, size, SHA-256) and
our signature over it. `tools/release/update-signature.py` describes the format.
`pack` makes the list, `deploy` signs it once the new build runs, and `release`
checks it against the packages and uploads it before the feed. The key is the
secret `UPDATE_SIGNING_KEY` of the environment `production`, so **nothing can be
signed that was not approved**. `deploy` also proves the key before it changes
the server: without a key that launchers know, a release stops there.

The launcher carries the public halves of two keys (`client/launcher/update-keys.pem`):
the one in GitHub, and a spare that is kept offline and never used otherwise.
Launchers from before #556 check nothing; they get the check with their next update.

Setting it up, once (owner). In a checkout of the repository, in a folder that
is not in it:

```sh
python3 tools/release/update-signature.py new-keys ~/sunward-keys
gh secret set UPDATE_SIGNING_KEY --env production < ~/sunward-keys/update-key.pem
```

Put both files in a password manager or on a stick in a drawer, delete the
folder, and commit `update-keys.pem`, which is public. **If both keys are lost,
no launcher takes an update again** and every player has to install the game anew.

If the key in GitHub leaks or is lost:

1. Set `UPDATE_SIGNING_KEY` to the spare: `gh secret set UPDATE_SIGNING_KEY --env production < update-key-spare.pem`.
2. Make a new pair elsewhere, and put into `update-keys.pem` the public halves of
   the spare and of one new key. The leaked one goes out.
3. Release. A launcher that has this update no longer takes the old key; the
   new one is the spare from now on.

### What a release is

Every successful production release (above) also publishes a GitHub
pre-release for the commit it rolled out: tag `vYYYY.MM.DD-<sha7>`, the
client exports from the candidate CI run packed by Velopack as version
`1.0.<deploy run number>` (`SpaceAdventure.AppImage`,
`SpaceAdventure-win-Setup.exe`, full + delta nupkgs, and the
`releases.{linux,win}.json` feeds), and notes made of a fixed header (what
is live, how to run the downloads) plus GitHub's generated list of merged
PRs since the previous `v*` tag (`tools/release/notes.sh`). It is the
`release` job of `.github/workflows/deploy.yml`; a failed rollout or smoke
means no release, so a release is always a build that was live.

Installed clients update themselves through the **launcher**, the
package's main exe (`client/launcher`; the Godot game is `game/` beside
it, docs/GDD.md "Launcher"): at start it asks the feed at the downloads
address, downloads the delta, shows RESTARTING…, exits, and Velopack swaps
the files and relaunches it. Loose builds (`client/build/<preset>`,
godot-cli flows) aren't installed and skip the check (DEV BUILD). Any
failure (the address down, a download stalled for 120 s) plays the
installed build. While the game runs the hidden launcher re-checks every
5 minutes (`SA_UPDATE_EVERY` overrides), downloads a newer release in the
background and writes its version to the marker file the game polls
(`SA_UPDATE_MARKER`), so the HUD shows "UPDATE … READY — restart the
game"; it applies when the game quits. The build is top-right on the HUD
(`v1.0.N · sha7` from `SA_BUILD_VERSION`, `dev` otherwise). The launcher
logs to `launcher.log` beside `sa.cfg` (`%APPDATA%\Godot\app_userdata\Space
Adventure\` on Windows, `~/.local/share/godot/app_userdata/Space
Adventure/` on Linux). To test an update locally, pack two versions of
`client/build/linux` with `vpk pack` into a directory and start the older
AppImage with `SA_UPDATE_SOURCE=<dir>` (docs/QA-STATUS.md, #196). That feed
needs signatures too: `update-signature.py` makes them with keys of your own,
and `SA_UPDATE_KEYS=<file with their public halves>` has the launcher accept them
(only together with `SA_UPDATE_SOURCE`).

An install from before #196 (the single Godot exe) updates into the
launcher the same way: its in-game launcher downloads, Velopack restarts
the main exe name, which is now the launcher. Its restart arguments are
Godot's engine arguments only (a `-- -serverUrl` is dropped, as before),
so it lands on the public server's launcher.

```sh
gh release list --limit 5
gh release download v2026.09.29-abc1234 -p '*Setup.exe'   # a specific build
```

Flip `--prerelease` off in the workflow when a build should become "Latest".

The landing page's download buttons hit `/download/windows` and
`/download/linux`, which redirect to the newest release carrying
`SpaceAdventure-win-Setup.exe` / `SpaceAdventure.AppImage`
(`server/internal/web/download.go`), so the links never go stale.

```sh
curl -sI https://sunwarddivide.com/download/windows | grep -i location
```

### Linux client host requirements (#202)

Found by running the released AppImage (1.0.113) in containers and
removing packages until it failed (evidence in pull request #212). A desktop
install of Ubuntu, Debian or Fedora has all of these; a minimal or server
install does not. x86-64 glibc only: on musl (Alpine) the AppImage's exe
is "not found".

**Mount.** The AppImage's runtime is static (no libfuse2 needed) but wants
`fusermount` or `fusermount3` on `PATH` and `/dev/fuse` (package `fuse3`).
Without them it prints "Cannot mount AppImage, please check your FUSE
setup"; `./SpaceAdventure.AppImage --appimage-extract-and-run` works
instead.

**Launcher** (Avalonia, X11 only: on Wayland it needs XWayland, i.e.
`DISPLAY` set). Missing one of the first five, it does not open and
says which, on stderr and in `launcher.log` (docs/GDD.md "Launcher").

| Needs | Debian / Ubuntu | Fedora | Without it |
|---|---|---|---|
| `libfontconfig.so.1` | `libfontconfig1` | `fontconfig` | no window |
| `libX11.so.6` | `libx11-6` | `libX11` | no window |
| `libICE.so.6` | `libice6` | `libICE` | no window |
| `libSM.so.6` | `libsm6` | `libSM` | no window |
| libssl 3 (or 1.1) | `libssl3` (24.04: `libssl3t64`) | `openssl-libs` | no window: `launcher: cannot start: missing system library libssl …` and the names tried (#207; before it, the window opened and the process aborted ~1 s later with only "No usable version of libssl was found") |
| CA certificates | `ca-certificates` | `ca-certificates` | runs, but `SERVER · UNREACHABLE` and sign-in cannot reach the site |

Not needed by the launcher: font files (Inter and the display font are
bundled; it ran with no font installed), libGL (it renders in software),
libXrandr / libXi / libXcursor / libXext (PLAY checks those for the game,
below). libstdc++, libgcc_s and zlib are
in every base image tried.

**Game** (`game/SpaceAdventure.x86_64`, Godot 4.7 .NET; PLAY starts it).
Linked only against glibc; everything else is loaded at run time. PLAY
checks the four X11 libraries first and, if one (or its dependency) is
missing, does not start the game and names it in the launcher's window
(#208); a game that exits with neither 0 nor 64 brings the window back
with its exit code and the path of its `godot.log`.

| Needs | Debian / Ubuntu | Fedora (names, not run) | Without it |
|---|---|---|---|
| `libXcursor.so.1`, `libXext.so.6`, `libXi.so.6` (and `libXrender.so.1`, a dependency of libXcursor and libXrandr) | `libxcursor1 libxext6 libxi6 libxrender1` | `libXcursor libXext libXi libXrender` | the launcher's window: `THE GAME CANNOT START · MISSING · <library>` (#208). The game alone: X11 driver fails ("Can't load XCursor dynamically" — also when only libXrender is gone —, "Can't load Xext …", "Can't load Xinput2 …"), Wayland fallback, then "Unable to create DisplayServer", exit 1 |
| `libXrandr.so.2` | `libxrandr2` | `libXrandr` | the launcher's window: `THE GAME CANNOT START · MISSING · libXrandr.so.2` (#208). The game alone: **segfault, exit 139, no message at all** |
| Vulkan (`libvulkan.so.1`) and a driver: wanted, not needed | `libvulkan1 mesa-vulkan-drivers` | `vulkan-loader mesa-vulkan-drivers` | the game draws with OpenGL instead: slower, and no more than eight lamps reach one surface |
| OpenGL 3.3 (`libGL.so.1`) or GLES 3 (`libEGL.so.1`) and a driver | `libgl1 libgl1-mesa-dri` | `mesa-libGL mesa-dri-drivers` | "Your video card drivers seem not to support the required OpenGL ES 3.0 version", exit 1 |
| `libasound.so.2` or `libpulse.so.0` | `libasound2` / `libpulse0` | `alsa-lib` / `pulseaudio-libs` | runs silent ("All audio drivers failed, falling back to the dummy driver") |
| libssl, CA certificates | as the launcher | as the launcher | cannot reach the server |

Not needed by the game: `libXinerama.so.1` (with it deleted the game
still reached its own start, #208).

A Wayland-only session (no XWayland) would also need `libwayland-client`,
`libwayland-cursor`, `libwayland-egl` and `libxkbcommon` for the game, and
the launcher cannot run there at all; neither was tested.

The site tells players the short version of this under Linux, "What your
system needs" (`server/internal/web/site/index.html`). Keep the two in step.

## Roll back

**Server only, fastest** (no client release, nothing to approve):

```sh
for d in sector-haven sector-space sector-tidemark sector-cinderbank sector-ilex sector-conflict sector-site server; do
  kubectl --context default -n space-adventure rollout undo deploy/$d; done
curl -s https://api.sunwarddivide.com/version    # the previous build id
```

This is for one mesh release back to another. Back to the single host of before the
mesh, by hand:

```sh
K="kubectl --context default -n space-adventure"
tools/release/hosts.sh --context default prepare        # gateway and hosts stop, and are waited for
$K rollout undo deploy/server --to-revision=<the single host's>
$K delete deploy -l app.kubernetes.io/name=sector
tools/release/hosts.sh --context default resume
```

Characters who were away from Haven start on it again, with what they had. Released
clients work with both.

The next release supersedes it. Every server build ever deployed is in
GHCR named by its subtree hash, so any older one can also be pinned by
hand (Deploy, "By hand").

**Server and clients, through the release path**: release an older
candidate.

```sh
gh run list --workflow ci --branch main --event push --status success --limit 30 \
  --json databaseId,headSha,createdAt --jq '.[] | [.databaseId, .headSha, .createdAt] | @tsv'
tools/release/resolve-candidate.sh <older ci run> <older sha>      # still eligible?
gh run rerun <older ci run>     # ONLY if its exports expired, and ONLY after #158 is merged
gh workflow run deploy.yml --ref main -f run_id=<older ci run> -f sha=<older sha> -f target=production
# add -f rerelease=true if that sha was already released today
```

The older sha must still be on `main` and not older than 66ccf37. Its
exports expire after 14 days; `gh run rerun` rebuilds them from that same
commit (and re-runs its tests) within 30 days of the run -- but before
#158 is merged a completed main CI run triggers the old automatic deploy,
so do not re-run one until then. Past 30 days, revert on `main` and
release the revert. The tooling comes from the dispatch revision, so a
candidate from before `tools/release/` existed works (proven with 25bb96f,
QA-STATUS).

The server rolls back to that build; the clients get a NEW pre-release
whose Velopack version is higher (`1.0.<new run number>`) but whose
contents are the older build. Installed clients only ever move to a
higher version, so they take it as an ordinary update (delta against the
newest release, quit, swap, relaunch) and end up on the old code. Do not
try to roll clients back by deleting the newer release: clients already
on it stay there (Velopack never downgrades), and the download links
(`/download/*`) follow the highest version in the feed.

**Across the vehicles' migration (014), a build needs its own database.** The
first start of a build with #335 or later takes every ship and rover out of the
bags and holds and makes a row in the `vehicle` table of each, once. A build
from before it starts on that database, but it does not read the table: nobody
has a ship or a rover, or what was in it. So going back over that line, by hand
or by an automatic undo, also needs the backup from before the release
([restore](#restore-a-backup-over-the-live-database)). Take one before you
release over it. After a wipe there is nothing to lose, and no restore is needed.

### What the cluster is running (inspect before recovering)

```sh
K="kubectl --context default -n space-adventure"
$K get deploy -L space-adventure/place                                              # the gateway `server` and the hosts
$K rollout history deploy/server
$K get rs -l app.kubernetes.io/name=server \
  -o custom-columns='REV:.metadata.annotations.deployment\.kubernetes\.io/revision,IMAGE:.spec.template.spec.containers[0].image,READY:.status.readyReplicas'
$K get deploy/server -o jsonpath='{.spec.template.spec.containers[0].image}{"\n"}'   # what it is trying to run
$K get pods -l app.kubernetes.io/name=server                                       # ErrImagePull? CrashLoopBackOff?
curl -s https://api.sunwarddivide.com/version                                       # what players get
```

### The undo rule

It holds for each deployment. If one of them fails, everything this run changed is
undone: the hosts first, `server` last and only if every host is. A host that this
run made is deleted instead (`removed deploy/sector-…, which this run had made`).
Then `hosts.sh resume` starts again whatever was stopped.


`rollout.sh` and `smoke.sh` undo automatically **only a revision this
dispatch created**. Ownership comes from the API server's answer to our
own write, never from a later read:

- the **baseline** (`baseline.sh`, before the write): revision,
  generation, image;
- the **write** (`apply.sh`: `kubectl apply -k … -o json` in production,
  `kubectl set image … -o json` in the rehearsal): the response's
  `metadata.generation` for each Deployment is the generation OUR write
  produced (measured on kind: the response carries the new generation but
  the OLD revision annotation, which the controller writes a moment later;
  an unchanged `set image` returns nothing). The write is made under a
  field manager with a new name each time, so the response's
  `metadata.managedFields` lists under that name exactly the fields this
  write changed: whether the pod template is one of them is written down
  too (measured on kind: an unchanged `apply` lists nothing, also right
  after somebody's `rollout restart`; a new image lists the template);
- the **applied record** (`baseline.sh --after-apply`): accepted only if
  the response generation is the baseline's (a no-op write) or the
  baseline's + 1 **and the response shows that our write changed the pod
  template** (without that the + 1 can be a restart that somebody made
  between the baseline and our unchanged write, #159), and, once the
  controller has settled (`observedGeneration >= generation`), the
  Deployment's generation EQUALS the response generation. Higher means
  someone wrote after us (a `rollout restart`, scale, edit) before the
  record was taken: no record. Revision and generation come from one GET.

All of these must hold, or there is no undo:

1. the deployment can be read now (retried);
2. an applied record exists (if it could not be established the run goes
   on, but nothing is undone);
3. the applied generation and revision differ from the baseline's -- this
   run's write changed the template (a no-op write leaves them equal, so a
   client-only release can never undo the server, even if someone
   restarted it meanwhile);
4. the current revision AND generation equal the applied record's -- the
   deployment has not **moved on** since (a `rollout restart`, a scale, a
   pause or a template change by anyone else bumps them, even with the
   same image);
5. it runs the image this run applied (`--applied-image`).

Nothing the scripts run before an undo changes generation or revision
(`rollout status` and the smoke pod do not touch the Deployment; checked
on kind, QA-STATUS).

The undo is **one guarded write**, never a bare `kubectl rollout undo`
(which takes no precondition, so a write landing between the decision and
the undo would be reverted along with ours):

- the decision (1-5) is made on **one read** of the Deployment object
  (`get -o json`), which also gives its `metadata.resourceVersion`;
- the baseline revision's pod template comes from the ReplicaSet this
  Deployment owns (by `ownerReferences` uid) whose
  `deployment.kubernetes.io/revision` is the baseline revision, minus the
  `pod-template-hash` label (as `rollout undo` does). If that ReplicaSet
  is gone (`revisionHistoryLimit`), or runs another image than the
  baseline's, there is no undo (exit 4);
- it is written as a JSON patch that replaces `/spec/template` and also
  sets `metadata.resourceVersion` to the decision read's value. A patch
  that carries a resourceVersion is a precondition: the API server
  refuses it whole with `409 Conflict` ("the object has been modified")
  if anything changed the object after the decision, and does not retry
  it (measured on kind, QA-STATUS);
- a refusal is never retried blindly: the script **re-decides** on a fresh
  read -- the whole decision again (readable, applied record, revision and
  generation still the applied record's, image ours, baseline ReplicaSet
  present with the baseline image). If all of it still holds (only status
  or resourceVersion moved, as the controller does while a failing
  rollout churns), it writes again with the NEW resourceVersion. If
  anything fails on the re-read: `no undo: deploy/server changed while
  undoing (…)`, exit 4, no further write. At most 3 guarded writes; all
  refused: `no undo: could not write on a stable object`, exit 4. Nothing
  is reverted in either exit-4 case.

It is then waited on and **verified by image** (the restored template gets
a new revision number, so the number proves nothing). A `rollout status`
that errors without a verdict (connection refused, API proxy down) is
retried and then treated as "cannot tell", never as a failed rollout. An
empty `/version` answer is retried and then treated the same way. Alloy is
never undone automatically (no applied image is claimed for it). So a
**client-only release** -- the server already on the build, `apply` a
no-op -- never touches a healthy server: if its smoke fails, the run stops
with exit 4 and nothing is reverted.

**What is left.** Generation is the API server's own counter for a
Deployment's spec -- and, measured on kind, its metadata.annotations too
(`kubectl annotate` bumps it; `kubectl label` does not). So any spec or
annotation write by anyone between the baseline and the applied record
shows up as a mismatch, and any write of any kind between a decision read
and its guarded write refuses that write (then the re-decision sees a
spec/annotation change and stops, or sees only status/labels moved and
writes again). What is not detected: label-only and status writes between
the baseline and the decision read. They create no revision, and the undo
replaces only `/spec/template`, so they survive it untouched. The one
false "no undo" left: three guarded writes in a row each losing to
another write within the sub-second gap after its own decision read --
exit 4 "could not write on a stable object", the failed build stays live,
recover by hand per (c).

`RELEASE_TEST_PAUSE_BEFORE_UNDO=<seconds>` is a **test-only** hook (the
kind proof in QA-STATUS): it pauses between the decision read and the
guarded write (before every attempt). It is unset by default;
`check-triggers.py` refuses it in any workflow.

Exit codes (`tools/release/lib-deploy.sh`): **0** passed; **1** failed,
this run's change undone and verified (`rolled back deploy/server:
verified on the baseline image …`); **3** failed, undo attempted, recovery
**INCOMPLETE**; **4** failed, **no undo attempted**. Every non-zero blocks
the release.

### (a) Rollout failed

"Rollout — complete, or undo this run's change" failed: the new pods never
became ready within 180 s (bad image tag, crash loop, failing probe).
`rollout.sh` printed the revision history, the image per revision and the
pod states, then applied the undo rule. Exit 1: the last line is `rolled
back deploy/server: verified on the baseline image <image> (baseline
revision N, now revision M), rollout complete` -- recovered. Exit 4 or 3:
next sections. Smoke did not run; nothing was released. **The game is down
while a server rollout is stuck** (the old pod has already stopped, #257), so
on exit 4 or 3 recover by hand at once. If it was **Alloy** that
failed, nothing is undone (exit 4) and the server may already be on the
new build with no release: fix and dispatch again, or `rollout undo
deploy/server --to-revision=<baseline>` by hand to match the previous
release.

### (b) Smoke failed

Rollout completed but `/version` was not the build (`smoke failed (serves
'X', expected 'Y')`). Exit 1: `smoke.sh` undid this run's change to the
baseline revision and verified the image -- recovered; nothing released.
Exit 4 or 3: next sections.

### (c) No undo was attempted (exit 4)

The job says which: `no undo: this run did not change deploy/server
(revision N unchanged …)` (a no-op rollout: the server was already this
build before the run), `no undo: cannot read deploy/server now` / `the
rollout status … could not be read` / `/version could not be read`
(the cluster or the proxy was unreachable), `no undo: ownership cannot be
established — no applied record` (the state right after the apply was
never captured), `no undo: deploy/server has moved on since this run's
apply (applied: revision A, generation G; now: …)` (a restart, scale,
pause or template change after this run's apply -- possibly a person
fixing things: do not fight it), `no undo: cannot confirm deploy/server is
this run's change (it runs …, this run applied …)` (someone else changed
the image), `no undo: deploy/server changed while undoing (resourceVersion
A at the decision, B now; …)` (a write landed between the decision and
the guarded undo, which was refused -- nothing reverted), `no undo: could
not write on a stable object` (three guarded writes each refused while
the re-decision still found the change ours: inspect and undo by hand),
`no undo: the
ReplicaSet of deploy/server's baseline revision N no longer exists`
(history limit) / `ReplicaSet … runs '…', not the baseline's` / `cannot
list the ReplicaSets`, or `no applied image given` (Alloy). The
baseline, the applied record and the current state are printed above that
line. By hand:
inspect (above); compare the live revision and image with the printed
baseline; check `/version`. If the live server is healthy and the right
build, there is nothing to recover -- find out why the check failed (a
smoke pod that could not be scheduled, the proxy) and dispatch again. If it
is wrong and it is this run's change, undo it explicitly with `rollout undo
deploy/server --to-revision=<baseline revision>` and verify the image. If
someone else changed it, talk to them first.

### (d) Undo did not complete (exit 3)

`recovery INCOMPLETE: …`, with the baseline and the current state: the
guarded undo write failed while the object was unchanged (API error), its wait timed out, the state could not be read
afterwards, or the image after the undo is not the baseline's. (A guarded
write refused because the object changed is exit 4, (c), not this.) The script
never prints "rolled back" in this case. Inspect (above), pick the newest
revision whose image is a known-good build (normally the printed
baseline's), and pin it:

```sh
$K rollout undo deploy/server --to-revision=<good revision>
$K rollout status deploy/server --timeout=180s
$K get deploy/server -o jsonpath='{.spec.template.spec.containers[0].image}{"\n"}'
curl -s https://api.sunwarddivide.com/version
```

If no listed revision is good, pin a GHCR build by hand (Deploy, "By
hand"). From a laptop, `--context default` needs the tailnet; the CI
identity cannot be borrowed.

## Postgres

CNPG runs `space-db` with 2 instances; failover is automatic. Useful:

```sh
kubectl --context default -n space-adventure get cluster space-db   # PRIMARY column
kubectl --context default -n space-adventure exec space-db-1 -- psql -U postgres -d app -c 'select count(*) from player;'
```

**Commits wait for the standby** (`postgresql.synchronous` in
`deploy/prod/10-postgres.yaml`), so a failover loses nothing that was saved.
Without a standby they go on alone (`preferred`), and what is written then
exists once. Check it, and that the standby keeps up:

```sh
kubectl --context default -n space-adventure exec space-db-1 -- psql -U postgres -tAc \
  "SELECT current_setting('synchronous_standby_names'), application_name, state, sync_state, replay_lag FROM pg_stat_replication;"
```

`sync_state` must be `quorum`; `async`, or no row at all, means one copy. Ask
the primary: on the standby the query returns nothing.

App credentials live in secret `space-db-app` (CNPG-generated, not in git).

## Backups and the restore drill

Nightly `db-backup` CronJob pg_dumps to the `db-backups` PVC (pinned to
panda2), keeping 14. The drill — run it for real (C50), not on paper:

```sh
# 1. Trigger a fresh backup now
kubectl --context default -n space-adventure create job --from=cronjob/db-backup drill-backup
kubectl --context default -n space-adventure wait --for=condition=complete job/drill-backup --timeout=120s

# 2. Restore into a scratch database and count rows. Notes hard-won by the
#    first drill: the image major must match the cluster's Postgres major
#    (pg_dump refuses newer servers); creating a database needs the
#    SUPERUSER secret (the app user cannot); and drop/create must be two
#    separate -c calls (one -c is one transaction, and DROP DATABASE
#    refuses to run in one).
kubectl --context default -n space-adventure run drill-restore -i --restart=Never \
  --image=ghcr.io/cloudnative-pg/postgresql:18 --overrides='{"apiVersion":"v1","spec":{"nodeSelector":{"kubernetes.io/hostname":"panda2"},"containers":[{"name":"drill-restore","image":"ghcr.io/cloudnative-pg/postgresql:18","stdin":true,"command":["/bin/sh"],"volumeMounts":[{"name":"b","mountPath":"/backups"}],"env":[{"name":"SU","valueFrom":{"secretKeyRef":{"name":"space-db-superuser","key":"uri"}}}]}],"volumes":[{"name":"b","persistentVolumeClaim":{"claimName":"db-backups"}}]}}' <<'EOF'
set -eu
latest=$(ls -t /backups/space-db-*.sql.gz | head -1)
echo "restoring $latest"
base=${SU%/*}
psql -q "$base/postgres" -c 'drop database if exists drill;'
psql -q "$base/postgres" -c 'create database drill;'
gunzip -c "$latest" | psql -q "$base/drill" >/dev/null
echo "players in restored backup: $(psql "$base/drill" -tAc 'select count(*) from player;')"
psql -q "$base/postgres" -c 'drop database drill;'
EOF
kubectl --context default -n space-adventure logs drill-restore | tail -3
kubectl --context default -n space-adventure delete pod drill-restore
```

Drilled 2026-09-02: failover in ~60 s with zero row loss; restore counted
the live row count out of the backup.

### Restore a backup over the live database

This throws away what the database holds now. Only on the owner's word, and
take a backup of the present state first. `<file>` is a plain `.sql` file, from
`wipe-characters.sh` or an unpacked nightly backup.

```sh
K="kubectl --context default -n space-adventure"
DB=$($K get pods -l cnpg.io/cluster=space-db,cnpg.io/instanceRole=primary -o name)
grep -c 'OWNER TO app' <file>       # 0: made with --no-owner, see below
$K scale deploy -l 'app.kubernetes.io/name in (server, sector)' --replicas=0
$K wait --for=delete pod -l 'app.kubernetes.io/name in (server, sector)' --timeout=120s
{ echo 'DROP SCHEMA public CASCADE; CREATE SCHEMA public AUTHORIZATION pg_database_owner;'; cat <file>; } |
  $K exec -i $DB -c postgres -- psql -U postgres -d app -X -q -v ON_ERROR_STOP=1 --single-transaction
$K exec $DB -c postgres -- psql -U postgres -d app -c 'SELECT count(*) FROM player' -c "SELECT DISTINCT tableowner FROM pg_tables WHERE schemaname = 'public'"
$K scale deploy -l 'app.kubernetes.io/name in (server, sector)' --replicas=1
```

It is one transaction: if the restore fails, the old data is still there. The
tables must belong to `app`. If they belong to `postgres`, the server stops with
`permission denied for table schema_version`. That is what a file made with
`--no-owner` does (`wipe-characters.sh` did so until #357): put
`SET SESSION AUTHORIZATION app;` between the `CREATE SCHEMA` and the file.

To rotate the superuser password: patch the `password` key of
`space-db-superuser` — CNPG applies it to the database and regenerates the
`uri` keys within seconds. (Done 2026-09-02 after debug output echoed the
old one into container logs.)

## Wipe every character (#271)

Only on the owner's word, by a person, and never while a release is changing
the server. It deletes every character with its bags, equipment, credits, skills
and missions, all buildings, chests and banks, every ship and rover with its
hold, and the training progress. Accounts stay: people sign in as before and
make a new character.

```sh
tools/release/wipe-characters.sh --context default --backup-dir ~/sa-backups                    # shows the counts, changes nothing
tools/release/wipe-characters.sh --context default --backup-dir ~/sa-backups --yes-delete <n>   # <n> = the characters it showed
```

It stops the server, takes a backup and checks it, deletes in one transaction,
and starts the server again, also when a step failed. The game is down
meanwhile. The backup holds e-mail addresses and password hashes: keep it
private, and delete it when it is no longer needed. To undo a wipe,
[restore](#restore-a-backup-over-the-live-database) that file.

It stops before it changes anything if the database has a table it does not
know. `TestWipeKnowsEveryTable` fails first, in the pull request that adds one.

Proven on kind with production's manifests (CloudNativePG, Postgres 18), with
the restore. On production only the counts have been read.

## Haven's launch (#357)

Done on 2026-12-24: characters and buildings wiped, then the release with Haven;
accounts stayed. The old 150 m planet is deleted, so no build from after that
serves it and `SA_WORLD=home` stops a server with an error. **Do not go back to a
release from before the launch:** it would start the old planet on Haven's
characters. If it ever has to be, restore a backup from before the launch with
it.

## Why there is no NetworkPolicy

There was one (Postgres reachable only from the server, its replicas and
the backup job). This cluster's k3s network-policy enforcement is broken
for CROSS-NODE pod traffic: with the policy in place, even an
allow-all-pods rule blocked any cross-node connection (same-node passed;
probed 2026-09-02 with labeled busybox pods on pinned nodes). The trap it
set: the game server kept working on connections pooled from before
enforcement and would have lost Postgres on its next restart. A fence
that blocks legitimate traffic depending on pod placement is worse than
no fence, so the policy is gone; in-cluster Postgres exposure is guarded
by scram auth with generated credentials and by not being on the
ingress. If the fence is ever wanted, fix the CNI first (flannel/netpol
cross-node — a cluster-level repair, not a manifest) and re-probe.

A node-death drill: `kubectl delete pod space-db-1` (or cordon+drain its
node) and watch the PRIMARY column move with no server restart needed.

## Player limits

How many players the game and each place take is `deploy/prod/game/limits.json`
([PLAYER-LIMITS](PLAYER-LIMITS.md)); it is released like everything else. Without a
release, for now and until the next one:

```sh
kubectl --context default -n space-adventure edit configmap limits   # the hosts and the gateway have it within about 1.5 minutes
kubectl --context default -n space-adventure logs deploy/server --tail=50 | grep limits:   # says if it could not be used
```

A lower number sends nobody away. `"players": 0` keeps new players out before
maintenance: they wait in the login line, and those who play go on. Who waits and for
what is `space_adventure_line{for}`. The gateway holds the line in memory: a restart
forms it anew, those who played in the last 5 minutes first.

Accounts that no limit keeps out (IDs from the `account` table, commas between them);
the gateway reads them when it starts:

```sh
kubectl --context default -n space-adventure create secret generic always-admit --from-literal=SA_ALWAYS_ADMIT=<id>,<id>
kubectl --context default -n space-adventure rollout restart deploy/server   # everybody reconnects
```

## Logs

```sh
kubectl --context default -n space-adventure logs deploy/sector-haven --tail=100   # or another place; `server` is the gateway
kubectl --context default -n space-adventure logs jobs/db-backup --tail=20   # last backup
```

## Metrics (and logs, traces)

The server serves Prometheus `/metrics` on its own port, 9100 (never the
ingress: that routes the whole public origin). Grafana Alloy, in the same
namespace, reads the `ServiceMonitor`, scrapes it, stamps `env="prod"`
and `cluster="pandas"` on every series, and pushes OTLP to the LGTM box
at `192.168.1.112:4317`. The kind stack does the same with `env="kind"`,
`cluster="kind-space-adventure"` (part of `make up`), so the two are one
label apart in any query: `{env="prod"}` vs `{env="kind"}`.

A production release deploys Alloy and the ServiceMonitor with everything else
(`deploy/prod` includes `deploy/observability/prod`). What CD cannot do
is the cluster-scoped half — the CRD, Alloy's ClusterRole, node-exporter (a
DaemonSet), kube-state-metrics (reads the state of every pod), and widening
its own Role — so that is a one-time bootstrap by hand, BEFORE the first
deploy that carries it (the same category as the namespace, the CNPG
operator and the ghcr-pull secret):

```sh
kubectl --context default apply -f deploy/prod/05-rbac.yaml        # CI's widened Role: admin-applied, or CD may not grant it to itself
kubectl --context default apply -k deploy/observability/bootstrap  # CRD, Alloy's ClusterRole, node-exporter, kube-state-metrics
kubectl --context default wait --for condition=established crd/servicemonitors.monitoring.coreos.com
```

Re-run only if `bootstrap/` or the CI Role changes (a CRD bump, a new
CI permission).

Is it flowing? Alloy's own counters, before looking at Grafana:

```sh
kubectl --context default -n space-adventure port-forward deploy/alloy 12345 &
curl -s localhost:12345/metrics | grep -E 'otelcol_exporter_(sent|send_failed)_metric_points'
```

`sent` climbing and `send_failed` flat is healthy. The same counters
exist for the other two signals: `otelcol_exporter_sent_log_records_total`
and `otelcol_exporter_sent_spans_total`.

The dashboards are in Grafana's folder "Apps", tag `sunward-divide`:
`http://192.168.1.112:3000/d/space-adventure` is the first to open (is it up, is
it full, is it slow, what broke) and links to the mesh, the cluster and the
gameplay. They and the alerts are code in the owner's `metrics` repo, which puts
them on the box; nothing here pushes to Grafana. The `env` variable picks prod or
kind.

What is collected, all with `env` and `cluster`:

| `job` | From | What |
|---|---|---|
| `server` | the gateway | `space_adventure_players{place}`, `_limit{place}` (`game` is all of it), `_sent_bytes_total`, `_gateway_streams`, `_gateway_ends_total{reason}`, `_gateway_login_seconds`, `_gateway_dial_errors_total`, `_gateway_switches_total{how}`, `_limits_file_errors_total`, `_line{for}`, `_line_wait_seconds`, `_line_ends_total{how}`, `_idle_kicks_total` |
| `sector-<place>` | each host | the ticks (below), `_players_online`, `_line{for="arrival"}` (ships that wait to get in), `_line_wait_seconds`, `_line_ends_total{how}`, `_logins_total{result}`, `_rtt_seconds`, `_snapshots_dropped_total`, `_commands_total{op,status}`, `_entities{kind}`, `_player_deaths_total`, `_kills_total{what}`, `_credits_total{flow}`, `_chat_total`, `_mesh_crossings_total{outcome}`, `_mesh_freeze_seconds`, `_mesh_lease_age_seconds`, `_store_seconds{op}`, `_store_errors_total{op}` |
| `sector-site` | the account site | `_passwords_total{how}`: done, or busy (told to try again) |
| all of them | | `_build_info{build}` (equals `/version`), `_mesh_db_seconds{op}`, `go_sql_*{db_name="mesh"}`, `go_*`, `process_*` |
| `node-exporter` | each node | processor, memory, disks, pressure, temperature |
| `cadvisor` | each kubelet | every container's processor, memory and network, and how often it was held back |
| `kube-state-metrics` | Kubernetes | pods ready, restarts and why, the last good backup |
| `postgres` | CloudNativePG | connections, replication, WAL, size, transactions |
| `traefik` | the ingress | requests, how long they took, open connections |

A new series of ours needs nothing else: it is on `/metrics`, so it is collected.
One of the last five is only collected if `deploy/observability/base/config.alloy`
names it: the box that stores them is small.

`space_adventure_tick_seconds` is the one that matters: a tick has 50 ms.
`space_adventure_tick_phase_seconds{phase=...}` splits it into `lock`, `sim`,
`encode`, `fanout` and `after`, and `space_adventure_tick_late_seconds` is how
late ticks start. A label never holds a player, a name or a token. Measure a
server under load with `test/mesh-baseline.sh`, never against kind or production.

**Logs.** The server writes JSON lines to stdout (`log/slog`; every
`log.Printf` arrives as `level=INFO`). Alloy tails every pod's stdout in
`space-adventure` through the API server (`loki.source.kubernetes`, which
is why its ClusterRole has `pods/log get`), lifts the pod's labels into
OTLP resource attributes, and pushes OTLP to the LGTM box -- Loki :3100 is
not reachable from the clusters, OTLP is the only way in. Index labels:
`service_name` (`space-adventure-` + the pod's `app.kubernetes.io/name`:
`-sector` the hosts, `-server` the gateway, `-postgres`, `-alloy`), `deployment_environment` (kind|prod),
`k8s_cluster_name`, `k8s_namespace_name`, `k8s_pod_name`,
`k8s_container_name`. In Grafana Explore → Loki:

```logql
{service_name="space-adventure-sector", deployment_environment="prod"} | json | msg=~"slow tick.*"
```

**Traces.** With `OTEL_EXPORTER_OTLP_ENDPOINT` set (the manifests set
`http://alloy:4317`; unset = no tracer, zero cost -- tests run without
it) the server exports spans to Alloy's OTLP receiver (Service `alloy`,
:4317), which stamps `k8s.cluster.name` and forwards them. Resource:
`service.name=space-adventure-server`, `service.version` = `/version`,
`deployment.environment` from `DEPLOY_ENV`. One trace is one player
session: root `join` (attrs `player.id`, `player.has_token`), children
`store.get_player`, a `cmd` per command (`cmd.opcode`, `cmd.status`) and
the autosave `store.put_player`s. Ticks are never traced except
`tick.slow`, emitted only past the 5 ms slow-tick line and spanning the
real tick. In Grafana Explore → Tempo (TraceQL):

```
{resource.service.name="space-adventure-server" && resource.deployment.environment="prod" && name="join"}
{name="tick.slow"}
```

Without the bootstrap's latest version Alloy still runs and ships what it may
read; what is missing shows as `forbidden` in `kubectl logs deploy/alloy`, and as
empty panels on the cluster's dashboard.

## CD plumbing (when a production release cannot reach the cluster)

- Actions joins the tailnet as `tag:ci` (ephemeral; devices self-remove).
- kubectl goes through `tailscale-operator.perch-acrux.ts.net` (the
  operator's API proxy, `APISERVER_PROXY=true` via helm value
  `apiServerProxyConfig.mode`).
- The ACL grant maps `tag:ci` → group `ci-deployers`;
  `deploy/prod/05-rbac.yaml` is that group's entire authority.
- Secrets: `TS_OAUTH_CLIENT_ID` / `TS_OAUTH_SECRET` in the repo
  (Tailscale OAuth client, writable `auth_keys`, tag `tag:ci`); recommended
  to move into the `production` environment (Deploy, "Protect the
  production environment"). Only the `deploy` job reads them.
- Image pulls: the GHCR package is private; the namespace holds a
  hand-created `ghcr-pull` docker-registry secret from a classic PAT
  scoped to read:packages ONLY. Rotate by recreating:

  ```sh
  kubectl --context default -n space-adventure create secret docker-registry ghcr-pull \
    --docker-server=ghcr.io --docker-username=stevenholder --docker-password=<PAT> \
    --dry-run=client -o yaml | kubectl --context default apply -f -
  ```
