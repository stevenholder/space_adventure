#!/usr/bin/env python3
"""check-triggers.py must pass the real workflows and fail each way back
to automatic releases (#152). Run: python3 tools/release/test_check_triggers.py"""
import pathlib
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent.parent
GUARD = HERE / "check-triggers.py"
REAL = REPO / ".github" / "workflows"

# The pre-#152 shape: CD chained on CI.
OLD_DEPLOY = """
name: deploy
on:
  workflow_run:
    workflows: [ci]
    types: [completed]
    branches: [main]
permissions:
  contents: write
jobs:
  deploy:
    if: github.event.workflow_run.conclusion == 'success'
    runs-on: ubuntu-latest
    steps:
      - uses: tailscale/github-action@v3
        with:
          oauth-client-id: ${{ secrets.TS_OAUTH_CLIENT_ID }}
      - run: cd deploy/prod && kubectl apply -k .
  release:
    needs: deploy
    runs-on: ubuntu-latest
    steps:
      - run: gh release create v1 publish/*
"""


def guard(d):
    r = subprocess.run([sys.executable, str(GUARD), str(d)], capture_output=True, text=True)
    return r.returncode, r.stdout


def case(name, want_fail, edit, expect=""):
    with tempfile.TemporaryDirectory() as t:
        d = pathlib.Path(t)
        for f in REAL.glob("*.y*ml"):
            shutil.copy(f, d / f.name)
        edit(d)
        rc, out = guard(d)
        ok = (rc != 0) == want_fail and expect in out
        print(("ok   " if ok else "FAIL ") + name)
        if not ok:
            print("     " + out.replace("\n", "\n     "))
        return ok


def sub(f, old, new):
    def edit(d):
        p = d / f
        s = p.read_text()
        assert old in s, f"{old!r} not in {f}"
        p.write_text(s.replace(old, new, 1))
    return edit


def write(f, text):
    return lambda d: (d / f).write_text(text)


results = [
    case("the real workflows pass", False, lambda d: None, "OK"),
    case("pre-#152 deploy.yml (workflow_run) fails", True, write("deploy.yml", OLD_DEPLOY), "exactly workflow_dispatch"),
    case("deploy.yml gains a push trigger", True,
         sub("deploy.yml", "on:\n  workflow_dispatch:", "on:\n  push:\n    branches: [main]\n  workflow_dispatch:"), "exactly workflow_dispatch"),
    case("deploy.yml gains a tag/release trigger", True,
         sub("deploy.yml", "on:\n  workflow_dispatch:", "on:\n  release:\n    types: [published]\n  workflow_dispatch:"), "exactly workflow_dispatch"),
    case("deploy.yml becomes reusable (workflow_call)", True,
         sub("deploy.yml", "on:\n  workflow_dispatch:", "on:\n  workflow_call:\n  workflow_dispatch:"), "exactly workflow_dispatch"),
    case("ci.yml publishes a release", True,
         sub("ci.yml", "      - run: go vet ./...", "      - run: go vet ./...\n      - run: gh release create vX"), "ci.yml: contains gh release"),
    case("another workflow uses the tailnet secret", True,
         write("sneaky.yml", "on: push\njobs:\n  j:\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo ${{ secrets.TS_OAUTH_SECRET }}\n"), "sneaky.yml: contains tailnet secret"),
    case("another workflow applies deploy/prod", True,
         write("sneaky.yml", "on: push\njobs:\n  j:\n    runs-on: ubuntu-latest\n    steps:\n      - run: kubectl apply -k deploy/prod\n"), "kubectl apply -k deploy/prod"),
    case("the production gate on deploy is dropped", True,
         sub("deploy.yml", "    needs: prepare\n    if: inputs.target == 'production' && github.ref == 'refs/heads/main'",
             "    needs: prepare\n    if: inputs.target == 'production'"), "job deploy"),
    case("deploy leaves the production environment", True,
         sub("deploy.yml", "    environment:\n      name: production\n", "    environment:\n      name: staging\n"), "outside environment: production"),
    case("the rehearsal reads a secret", True,
         sub("deploy.yml", "      CTX: kind-sa-rehearsal", "      CTX: kind-sa-rehearsal\n      X: ${{ secrets.TS_OAUTH_SECRET }}"), "job rehearse"),
    case("the rehearsal gets write permission", True,
         sub("deploy.yml", "  rehearse:\n    needs: prepare\n    if: inputs.target == 'rehearsal'\n    runs-on: ubuntu-latest\n    permissions:\n      contents: read",
             "  rehearse:\n    needs: prepare\n    if: inputs.target == 'rehearsal'\n    runs-on: ubuntu-latest\n    permissions:\n      contents: write"), "job rehearse"),
    case("production deploy drops the strict re-check", True,
         sub("deploy.yml", '          tools/release/resolve-candidate.sh "$RUN_ID" "$SHA" > /dev/null\n', "          true\n"), "lacks a strict"),
    case("production deploy re-checks with --rehearsal", True,
         sub("deploy.yml", '          tools/release/resolve-candidate.sh "$RUN_ID" "$SHA" > /dev/null\n',
             '          tools/release/resolve-candidate.sh --rehearsal "$RUN_ID" "$SHA" > /dev/null\n'), "--rehearsal"),
    case("release job resolves with --rehearsal", True,
         sub("deploy.yml", "      - name: Notes\n        run: tools/release/notes.sh",
             "      - run: tools/release/resolve-candidate.sh --rehearsal 1 x\n      - name: Notes\n        run: tools/release/notes.sh"), "job release is gated on production but runs the resolver with --rehearsal"),
    case("top-level write-all", True, sub("deploy.yml", "permissions: {}", "permissions: write-all"), "top-level permissions"),
]
print(f"check-triggers: {sum(results)}/{len(results)} cases pass")
sys.exit(0 if all(results) else 1)
