#!/usr/bin/env python3
"""Guard (#152): only a manual dispatch can reach production or publish.

Fails (exit 1, one line per violation) unless, across .github/workflows/:

  1. deploy.yml's `on:` is exactly `workflow_dispatch` (no push, merge,
     workflow_run, release, tag, schedule or workflow_call path).
  2. No other workflow contains a production marker: the tailnet secrets
     (TS_OAUTH_*), the tailscale action, `kubectl apply -k deploy/prod`,
     `gh release create`, a releases API write, or a registry push.
  3. Inside deploy.yml, every job holding a production marker or a write
     permission (contents/packages: write) or a non-default secret is gated
     by `if:` on the production target AND on refs/heads/main.
  4. The production deploy job runs in the `production` environment, and
     re-runs tools/release/resolve-candidate.sh STRICT (no --rehearsal)
     in a step before the first one that touches production.
  5. No job gated on production passes --rehearsal to the resolver.

  tools/release/check-triggers.py [workflows-dir]   (default .github/workflows)
"""
import pathlib
import re
import sys

import yaml

MARKERS = [
    (re.compile(r"TS_OAUTH_"), "tailnet secret TS_OAUTH_*"),
    (re.compile(r"tailscale/github-action"), "tailscale action"),
    (re.compile(r"deploy/prod\b|kubectl\b[^\n]*\bapply\s+-k\b"), "kubectl apply -k deploy/prod"),
    (re.compile(r"gh\s+release\s+(create|upload|edit)"), "gh release create/upload/edit"),
    (re.compile(r"repos/[^\s]*/releases(?!/generate-notes)[^\s]*\s[^\n]*(-X\s*(POST|PATCH|PUT)|--method\s+(POST|PATCH|PUT))"), "releases API write"),
    (re.compile(r"docker\s+push|push:\s*true"), "registry push"),
]
STRICT = re.compile(r"resolve-candidate\.sh(?!\s+--rehearsal)\s")
LAX = re.compile(r"resolve-candidate\.sh\s+--rehearsal")
SECRET = re.compile(r"secrets\.(?!GITHUB_TOKEN\b)[A-Za-z_]+")


def on_block(doc):
    # YAML 1.1: a bare `on` key parses as boolean True.
    return doc.get("on", doc.get(True))


def flatten(obj):
    """Every key and string value of a job, one per line, as written."""
    if isinstance(obj, dict):
        return "\n".join(f"{k}\n{flatten(v)}" for k, v in obj.items())
    if isinstance(obj, list):
        return "\n".join(flatten(v) for v in obj)
    return str(obj)


def markers(text):
    return [name for rx, name in MARKERS if rx.search(text)]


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
        if f == deploy:
            on = on_block(doc)
            ok = on == "workflow_dispatch" or on == ["workflow_dispatch"] or (
                isinstance(on, dict) and set(on) == {"workflow_dispatch"})
            if not ok:
                keys = sorted(on) if isinstance(on, (dict, list)) else on
                errors.append(f"{f}: on: must be exactly workflow_dispatch, found {keys}")
            for name, job in (doc.get("jobs") or {}).items():
                jtext = flatten(job)
                perms = job.get("permissions")
                writes = isinstance(perms, dict) and any(
                    v == "write" for v in perms.values()) or perms == "write-all"
                hits = markers(jtext)
                secrets = SECRET.findall(jtext)
                if not (hits or writes or secrets):
                    continue
                gate = str(job.get("if", ""))
                if "production" in gate and LAX.search(jtext):
                    errors.append(f"{f}: job {name} is gated on production but runs the resolver with --rehearsal")
                if "production" not in gate or "refs/heads/main" not in gate:
                    why = ", ".join(hits + (["write permission"] if writes else []) + secrets)
                    errors.append(f"{f}: job {name} ({why}) is not gated by if: target == production && github.ref == refs/heads/main")
                if any("TS_OAUTH" in s for s in secrets) or "kubectl apply -k deploy/prod" in hits:
                    env = job.get("environment")
                    env = env.get("name") if isinstance(env, dict) else env
                    if env != "production":
                        errors.append(f"{f}: job {name} deploys production outside environment: production")
                    steps = [flatten(s) for s in job.get("steps") or []]
                    first_prod = next((i for i, t in enumerate(steps) if markers(t) or SECRET.search(t)), len(steps))
                    strict = next((i for i, t in enumerate(steps) if STRICT.search(t) and not LAX.search(t)), None)
                    if strict is None or strict > first_prod:
                        errors.append(f"{f}: job {name} lacks a strict resolve-candidate.sh re-check before its first production step")
            # The top-level permissions must not grant writes to every job.
            perms = doc.get("permissions")
            if perms == "write-all" or (isinstance(perms, dict) and "write" in perms.values()):
                errors.append(f"{f}: top-level permissions grant write to every job (rehearsal included)")
        else:
            for m in markers(text):
                errors.append(f"{f}: contains {m} — only deploy.yml (workflow_dispatch) may reach production or publish")
    for e in errors:
        print(f"check-triggers: {e}")
    if errors:
        return 1
    print(f"check-triggers: OK — {len(files)} workflows; production and publishing reachable only by workflow_dispatch of deploy.yml")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else ".github/workflows"))
