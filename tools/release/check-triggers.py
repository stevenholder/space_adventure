#!/usr/bin/env python3
"""Guard (#152): only a manual dispatch can reach production or publish.

Layer 1 -- deploy.yml, by STRUCTURE (parsed YAML, not substrings):

  * `on:` is exactly workflow_dispatch; top-level `permissions: {}`.
  * The job set is exactly EXPECTED below; an unknown job fails until it
    is added to the table (and reviewed).
  * Per job: the normalized `if:` expression equals the expected one
    (production jobs: inputs.target == 'production' && github.ref ==
    'refs/heads/main'; rehearsal jobs: inputs.target == 'rehearsal'),
    `needs` is exactly the expected set, `environment` is exactly the
    expected name (deploy: production, the one approval; release:
    production-release, main only and no reviewers, #232), and
    `permissions` is exactly the expected map (rehearsal jobs read-only).
  * Only the deploy job references a secret other than GITHUB_TOKEN,
    except pack and release, which may read RELEASE_TAG_TOKEN and the
    downloads bucket's R2_* and no other.
  * pack runs before deploy (deploy needs it, #244) and publishes
    nothing: only the release job may contain the publish command.
  * Ordered steps: in deploy, the strict resolver re-check and the
    not-superseded check run before the first production write (registry
    login/push, tailnet, kubectl apply); in release, the not-superseded
    check with --live-build runs before the publish step. No production
    job passes --rehearsal to the resolver.
  * Undo safety (second review of #158): in deploy, baseline.sh runs
    before the `kubectl apply`; in rehearse, before the `set image`. The
    applied record (baseline.sh --after-apply) runs after the apply / set
    image and before the first rollout.sh (third review). The write itself
    goes through tools/release/apply.sh --response <f> (no raw kubectl
    apply -k / set image / patch / edit / scale / restart in those jobs),
    and the applied record reads that same <f> (fourth review: ownership
    from the write's own response generation). Every rollout.sh
    / smoke.sh call in those jobs passes --baseline, --applied and
    --applied-image. rehearse keeps its no-op safety step (a smoke on an
    unchanged deployment, `if: inputs.fail_smoke == false`).
  * The key that signs the updates (UPDATE_SIGNING_KEY) is the deploy job's
    alone. That job proves it before its first production write, and signs
    after the last smoke, so what launchers accept was approved and ran.
  * hosts.sh prepare, which stops the single host before the mesh's hosts
    start, or the other way round, runs before baseline.sh in both jobs.

Layer 2 -- every OTHER workflow, by marker scan: it fails on the known
production markers (TS_OAUTH_* secrets, the updates' key, the tailscale action, deploy/prod
or `kubectl apply -k`, `gh release create/upload/edit`, releases API
writes, a registry push). It also holds each of them to read-only: top-level
`permissions: {contents: read}`, no job with a write permission, no
`environment:`, no secret but GITHUB_TOKEN, no pull_request_target.

Every workflow names an action by its full commit, not by a tag: whoever
controls an action can move its tag, and deploy.yml's run beside the secrets.

LIMITS, plainly: layer 2 recognises known markers and declared access only. It cannot prove
that an arbitrary new script, action or API call in another workflow does
not reach production. The real boundary is the `production` environment:
once TS_OAUTH_* exist only as environment secrets (not repository
secrets) and the environment allows only `main` with required reviewers,
nothing outside an approved deploy job can join the tailnet. See
docs/RUNBOOK.md "Protect the production environment".

  tools/release/check-triggers.py [workflows-dir]   (default .github/workflows)
"""
import pathlib
import re
import sys

import yaml

PROD_IF = "inputs.target == 'production' && github.ref == 'refs/heads/main'"
REH_IF = "inputs.target == 'rehearsal'"

# job: (if, needs, environment, permissions)
EXPECTED = {
    "prepare": (None, set(), None, {"contents": "read", "actions": "read"}),
    # id-token: Azure signs the Windows build for this job alone (sign.py).
    "pack": (PROD_IF, {"prepare"}, "production-release",
             {"contents": "read", "actions": "read", "id-token": "write"}),
    "deploy": (PROD_IF, {"prepare", "pack"}, "production",
               {"contents": "read", "packages": "write", "actions": "read"}),
    "release": (PROD_IF, {"prepare", "deploy"}, "production-release",
                {"contents": "write"}),
    "rehearse": (REH_IF, {"prepare"}, None, {"contents": "read"}),
    "release-rehearsal": (REH_IF, {"prepare", "rehearse"}, None,
                          {"contents": "read", "actions": "read"}),
}
# job: the secrets it may name (None = any)
RELEASE_SECRETS = {"secrets.RELEASE_TAG_TOKEN", "secrets.R2_ENDPOINT",
                   "secrets.R2_ACCESS_KEY_ID", "secrets.R2_SECRET_ACCESS_KEY"}
SECRET_JOBS = {"deploy": None, "pack": RELEASE_SECRETS, "release": RELEASE_SECRETS}

MARKERS = [
    (re.compile(r"TS_OAUTH_"), "tailnet secret TS_OAUTH_*"),
    (re.compile(r"UPDATE_SIGNING_KEY"), "the key that signs the updates"),
    (re.compile(r"tailscale/github-action"), "tailscale action"),
    (re.compile(r"deploy/prod\b|kubectl\b[^\n]*\bapply\s+-k\b"), "kubectl apply -k deploy/prod"),
    (re.compile(r"gh\s+release\s+(create|upload|edit)"), "gh release create/upload/edit"),
    (re.compile(r"repos/[^\s]*/releases(?!/generate-notes)[^\s]*\s[^\n]*(-X\s*(POST|PATCH|PUT)|--method\s+(POST|PATCH|PUT))"), "releases API write"),
    (re.compile(r"docker\s+push|push:\s*true"), "registry push"),
    (re.compile(r"downloads\.sh\s+publish\b|vpk\s+upload"), "upload to the downloads bucket"),
]
PINNED = re.compile(r"\./\S+|[\w./-]+@[0-9a-f]{40}")
ANY_SECRET = re.compile(r"\bsecrets\b(?!\.GITHUB_TOKEN\b)")
SECRET = re.compile(r"secrets\.(?!GITHUB_TOKEN\b)[A-Za-z0-9_]+")
STRICT = re.compile(r"tools/release/resolve-candidate\.sh\s+\"\$RUN_ID\"\s+\"\$SHA\"")
LAX = re.compile(r"resolve-candidate\.sh\s+--rehearsal")
NOT_SUPERSEDED = re.compile(r"tools/release/check-not-superseded\.sh\s+\"\$V\"(\s|$)")
LIVE_CHECK = re.compile(r"tools/release/check-not-superseded\.sh\s+\"\$V\"\s+--live-build\s+\"\$BUILD\"")
UPDATE_KEY = re.compile(r"tools/release/update-signature\.py\s+key\b")
UPDATE_SIGN = re.compile(r"tools/release/update-signature\.py\s+sign\b")
PROD_WRITE = re.compile(r"docker/login-action|docker\s+push|tailscale|kubectl\s+apply")
PUBLISH = re.compile(r"gh\s+release\s+create|downloads\.sh\s+publish\b|vpk\s+upload")
BASELINE = re.compile(r"tools/release/baseline\.sh\b(?![^\n]*--after-apply)")
BARE_TAG = re.compile(r"newTag:\s*\$")
PREPARE = re.compile(r"tools/release/hosts\.sh\b[^\n]*\sprepare\b")
APPLIED_REC = re.compile(r"tools/release/baseline\.sh\b[^\n]*--after-apply")
ROLLOUT = re.compile(r"tools/release/rollout\.sh\b")
APPLY = re.compile(r"tools/release/apply\.sh\b[^\n]*--(kustomize|set-image)\b")
TEST_HOOK = re.compile(r"RELEASE_TEST_[A-Z_]+")
RAW_WRITE = re.compile(r"kubectl\b[^\n]*\b(apply\s+-k|set\s+image|patch|edit|replace|scale|rollout\s+restart)\b")
RESPONSE_ARG = re.compile(r"--response\s+(\S+)")
GUARDED = re.compile(r"tools/release/(rollout|smoke)\.sh\b")


def on_block(doc):
    # YAML 1.1: a bare `on` key parses as boolean True.
    return doc.get("on", doc.get(True))


def flatten(obj):
    """Every key and string value, one per line, as written."""
    if isinstance(obj, dict):
        return "\n".join(f"{k}\n{flatten(v)}" for k, v in obj.items())
    if isinstance(obj, list):
        return "\n".join(flatten(v) for v in obj)
    return str(obj)


def markers(text):
    return [name for rx, name in MARKERS if rx.search(text)]


def norm_if(v):
    if v is None:
        return None
    s = str(v).strip()
    m = re.fullmatch(r"\$\{\{(.*)\}\}", s, re.S)
    if m:
        s = m.group(1)
    s = s.replace('"', "'")
    return re.sub(r"\s+", " ", s).strip()


def as_set(v):
    if v is None:
        return set()
    return {v} if isinstance(v, str) else set(v)


def env_name(v):
    return v.get("name") if isinstance(v, dict) else v


def first(steps, rx, exclude=None):
    for i, s in enumerate(steps):
        if rx.search(s) and not (exclude and exclude.search(s)):
            return i
    return None


def check_deploy(f, doc, errors):
    err = lambda m: errors.append(f"{f}: {m}")
    on = on_block(doc)
    if not (on == "workflow_dispatch" or on == ["workflow_dispatch"] or
            (isinstance(on, dict) and set(on) == {"workflow_dispatch"})):
        keys = sorted(on) if isinstance(on, (dict, list)) else on
        err(f"on: must be exactly workflow_dispatch, found {keys}")
    if doc.get("permissions") != {}:
        err(f"top-level permissions must be {{}} (each job declares its own), found {doc.get('permissions')!r}")
    jobs = doc.get("jobs") or {}
    for name in sorted(set(jobs) - set(EXPECTED)):
        err(f"unexpected job {name}: add it to EXPECTED in tools/release/check-triggers.py (and get it reviewed)")
    for name in sorted(set(EXPECTED) - set(jobs)):
        err(f"missing job {name}")
    for name, (want_if, want_needs, want_env, want_perms) in EXPECTED.items():
        job = jobs.get(name)
        if not isinstance(job, dict):
            continue
        got_if = norm_if(job.get("if"))
        if got_if != want_if:
            err(f"job {name}: if: must be {want_if!r}, found {got_if!r}")
        if as_set(job.get("needs")) != want_needs:
            err(f"job {name}: needs must be {sorted(want_needs)}, found {sorted(as_set(job.get('needs')))}")
        if env_name(job.get("environment")) != want_env:
            err(f"job {name}: environment must be {want_env!r}, found {env_name(job.get('environment'))!r}")
        if job.get("permissions") != want_perms:
            err(f"job {name}: permissions must be {want_perms}, found {job.get('permissions')}")
        text = flatten(job)
        secrets = set(SECRET.findall(text))
        if SECRET_JOBS.get(name, set()) is not None:
            secrets -= SECRET_JOBS.get(name, set())
            if secrets:
                err(f"job {name}: references {sorted(secrets)}; only {sorted(SECRET_JOBS)} may read secrets (pack, release: RELEASE_TAG_TOKEN and R2_* only)")
        if name != "release" and PUBLISH.search(text):
            err(f"job {name}: contains the publish command; only the release job publishes")
        if BARE_TAG.search(text):
            err(f"job {name}: newTag must be quoted: a build id of digits alone is a number in YAML, which kustomize refuses")
        if want_if == PROD_IF and LAX.search(text):
            err(f"job {name}: is a production job but runs the resolver with --rehearsal")
        if want_if == REH_IF:
            for m in markers(text):
                err(f"job {name}: rehearsal job contains {m}")
        # Shell line continuations joined, so one command is one line.
        steps = [flatten(s).replace("\\\n", " ") for s in job.get("steps") or []]
        if name == "deploy":
            w = first(steps, PROD_WRITE)
            w = len(steps) if w is None else w
            s = first(steps, STRICT, LAX)
            n = first(steps, NOT_SUPERSEDED)
            if s is None or s > w:
                err("job deploy: lacks a strict resolve-candidate.sh re-check before its first production write")
            if n is None or n > w:
                err("job deploy: lacks check-not-superseded.sh before its first production write")
            k = first(steps, UPDATE_KEY)
            if k is None or k > w:
                err("job deploy: lacks update-signature.py key before its first production write")
            g = first(steps, UPDATE_SIGN)
            smokes = [i for i, t in enumerate(steps) if "tools/release/smoke.sh" in t]
            if g is None or not smokes or g < smokes[-1]:
                err("job deploy: must sign the updates (update-signature.py sign) after smoke.sh")
        if name in ("deploy", "rehearse"):
            a = first(steps, APPLY)
            b = first(steps, BASELINE)
            if a is None:
                err(f"job {name}: no apply / set image step found")
            elif b is None or b > a:
                err(f"job {name}: baseline.sh must run before the apply / set image step")
            h = first(steps, PREPARE)
            if h is None or b is None or h > b:
                err(f"job {name}: hosts.sh prepare (the single host never runs beside the mesh) must run before baseline.sh")
            if a is not None:
                r = first(steps, ROLLOUT)
                ar = next((i for i, t in enumerate(steps) if i > a and APPLIED_REC.search(t)), None)
                if ar is None or r is None or ar > r:
                    err(f"job {name}: the applied record (baseline.sh --after-apply) must run after the apply / set image and before rollout.sh")
                else:
                    wresp = RESPONSE_ARG.search(steps[a].replace("\\\n", " "))
                    rresp = RESPONSE_ARG.search(steps[ar].replace("\\\n", " "))
                    if not wresp or not rresp or wresp.group(1) != rresp.group(1):
                        err(f"job {name}: the applied record must read the response file apply.sh wrote ({wresp.group(1) if wresp else None} vs {rresp.group(1) if rresp else None})")
            for i, t in enumerate(steps):
                joined = t.replace("\\\n", " ")  # shell line continuations
                if RAW_WRITE.search(joined):
                    err(f"job {name}: step {i} writes with raw kubectl ({RAW_WRITE.search(joined).group(0)[:60]!r}); go through tools/release/apply.sh so the write's response generation is kept")
                if APPLY.search(joined) and not RESPONSE_ARG.search(joined):
                    err(f"job {name}: step {i} calls apply.sh without --response")
                for call in re.findall(r"tools/release/(?:rollout|smoke)\.sh[^\n]*", joined):
                    if "--baseline" not in call or "--applied-image" not in call or not re.search(r"--applied\s", call):
                        err(f"job {name}: step {i} calls {call.split()[0]} without --baseline, --applied and --applied-image")
            if not any(GUARDED.search(t) for t in steps):
                err(f"job {name}: runs no rollout.sh / smoke.sh")
        if name == "rehearse":
            raw = job.get("steps") or []
            if not any(norm_if(st.get("if")) == "inputs.fail_smoke == false" and "tools/release/smoke.sh" in flatten(st)
                       for st in raw if isinstance(st, dict)):
                err("job rehearse: lacks the no-op safety step (smoke.sh with if: inputs.fail_smoke == false)")
        if name == "release":
            p = first(steps, PUBLISH)
            c = first(steps, LIVE_CHECK)
            if p is None:
                err("job release: no publish step")
            elif c is None or c > p:
                err("job release: lacks check-not-superseded.sh --live-build before the publish step")


def uses(doc):
    """Every action and reusable workflow the file names."""
    for job in (doc.get("jobs") or {}).values():
        for part in [job, *(job.get("steps") or [])]:
            if "uses" in part:
                yield str(part["uses"])


def check_other(f, doc, errors):
    err = lambda m: errors.append(f"{f}: {m}")
    if doc.get("permissions") != {"contents": "read"}:
        err(f"top-level permissions must be {{contents: read}}, found {doc.get('permissions')!r}")
    if "pull_request_target" in flatten(on_block(doc)):
        err("on: pull_request_target runs a stranger's pull request with this repository's rights")
    for name, job in (doc.get("jobs") or {}).items():
        perms = job.get("permissions") or {}
        if not isinstance(perms, dict) or "write" in perms.values():
            err(f"job {name}: has a write permission ({perms}); only deploy.yml may")
        if "environment" in job:
            err(f"job {name}: names an environment; only deploy.yml may")
    if ANY_SECRET.search(flatten(doc)):
        err("reads a secret; only deploy.yml may")


def main(root):
    root = pathlib.Path(root)
    errors = []
    files = sorted(list(root.glob("*.yml")) + list(root.glob("*.yaml")))
    deploy = root / "deploy.yml"
    if deploy not in files:
        errors.append(f"{deploy}: missing")
    for f in files:
        text = f.read_text()
        doc = yaml.safe_load(text) or {}
        # lib-deploy.sh's test-only hooks (a pause between the undo's
        # decision read and its guarded write) never run in a workflow.
        if TEST_HOOK.search(text):
            errors.append(f"{f}: sets {TEST_HOOK.search(text).group(0)} — a test-only hook of tools/release/lib-deploy.sh (QA-STATUS kind proof), never set in a workflow")
        for u in uses(doc):
            if not PINNED.fullmatch(u):
                errors.append(f"{f}: {u} is not pinned to a full commit")
        if f == deploy:
            check_deploy(f, doc, errors)
        else:
            check_other(f, doc, errors)
            for m in markers(text):
                errors.append(f"{f}: contains {m} — only deploy.yml (workflow_dispatch) may reach production or publish")
    for e in errors:
        print(f"check-triggers: {e}")
    if errors:
        return 1
    print(f"check-triggers: OK — {len(files)} workflows; deploy.yml matches its expected structure; "
          "no other workflow carries a known production marker")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else ".github/workflows"))
