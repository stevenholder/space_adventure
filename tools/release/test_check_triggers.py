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


DEP_HEAD = "  deploy:\n    needs: [prepare, pack]\n    if: inputs.target == 'production' && github.ref == 'refs/heads/main'\n"
REL_HEAD = "  release:\n    needs: [prepare, deploy]\n    if: inputs.target == 'production' && github.ref == 'refs/heads/main'\n"
STRICT_STEP = """      - name: Strict candidate re-check (no --rehearsal; a PR run is refused)
        run: |
          if [ "$REHEARSAL_ONLY" != false ]; then
            echo "::error::prepare marked this candidate rehearsal_only='$REHEARSAL_ONLY'; production needs a ci push run on main"
            exit 1
          fi
          tools/release/resolve-candidate.sh "$RUN_ID" "$SHA" > /dev/null

"""
AFTER_LOGIN = "      - name: Build and push (skipped when this server build already exists)\n"


def move_strict_after_login(d):
    p = d / "deploy.yml"
    s = p.read_text()
    assert STRICT_STEP in s and AFTER_LOGIN in s
    s = s.replace(STRICT_STEP, "", 1)
    s = s.replace(AFTER_LOGIN, STRICT_STEP + AFTER_LOGIN, 1)  # after docker login
    p.write_text(s)


BASE_STEP = """      - name: Baseline — what the cluster runs before this run changes it (fails if unreadable)
        run: tools/release/baseline.sh --namespace space-adventure --out "$RUNNER_TEMP/baseline.tsv" --may-create "$HOSTS" server alloy

"""
AFTER_APPLY = "      # Undo only what this run changed"  # after the apply and the applied record
REH_BASE = """      - name: Baseline — what the cluster runs before this run changes it (fails if unreadable)
        run: tools/release/baseline.sh --context "$CTX" --namespace space-adventure --out "$RUNNER_TEMP/baseline.tsv" --may-create "$HOSTS" server

"""
AFTER_SET = "      - name: Rollout — complete, or undo this run's change\n        run: |\n          images=()\n          for d in $HOSTS; do images+=(--applied-image \"$d=$LOCAL_IMG"


def move(block, anchor):
    def edit(d):
        p = d / "deploy.yml"
        s = p.read_text()
        assert block in s and anchor in s, (block[:40], anchor[:40])
        s = s.replace(block, "", 1)
        s = s.replace(anchor, block + anchor, 1)
        p.write_text(s)
    return edit


REH_APPLIED = """      - name: Applied record — accepted only at exactly our write's generation
        run: |
          tools/release/baseline.sh --context "$CTX" --namespace space-adventure --after-apply \\
            --baseline "$RUNNER_TEMP/baseline.tsv" --response "$RUNNER_TEMP/response.tsv" \\
            --out "$RUNNER_TEMP/applied.tsv" $HOSTS server
"""
DEP_APPLY = """          tools/release/apply.sh --namespace space-adventure --response "$RUNNER_TEMP/response.tsv" \\
            --kustomize candidate/deploy/prod $HOSTS server alloy
"""
REH_SET = """          tools/release/apply.sh --context "$CTX" --namespace space-adventure --response "$RUNNER_TEMP/response.tsv" \\
            --kustomize candidate/deploy/rehearsal $HOSTS server
"""
AFTER_SMOKE = "\n      # Every passing rehearsal also proves"
move_baseline_after_apply = move(BASE_STEP, AFTER_APPLY)
move_rehearse_baseline = move(REH_BASE, AFTER_SET)

EXTRA_JOB = "\n  sneaky:\n    needs: [prepare]\n    runs-on: ubuntu-latest\n    steps:\n      - run: echo hi\n"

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
    case("deploy: ref half of the gate dropped", True,
         sub("deploy.yml", DEP_HEAD, DEP_HEAD.replace(" && github.ref == 'refs/heads/main'", "")), "job deploy: if: must be"),
    case("deploy: || instead of &&", True,
         sub("deploy.yml", DEP_HEAD, DEP_HEAD.replace(" && ", " || ")), "job deploy: if: must be"),
    case("release: || instead of &&", True,
         sub("deploy.yml", REL_HEAD, REL_HEAD.replace(" && ", " || ")), "job release: if: must be"),
    case("release: gate wrapped in ${{ }} still passes (normalized)", False,
         sub("deploy.yml", REL_HEAD, REL_HEAD.replace("    if: inputs.target == 'production' && github.ref == 'refs/heads/main'",
                                                    "    if: ${{ inputs.target == 'production' &&   github.ref == 'refs/heads/main' }}")), "OK"),
    case("deploy does not wait for pack", True,
         sub("deploy.yml", DEP_HEAD, DEP_HEAD.replace("needs: [prepare, pack]", "needs: [prepare]")), "job deploy: needs must be"),
    case("pack publishes", True,
         sub("deploy.yml", "tools/release/pack.sh \"$V\" \"$LINUX_ART\" \"$WIN_ART\"\n\n      - name: Notes\n        run: tools/release/notes.sh \"$TAG\" \"$SHA\" \"$PREV\" \"$BUILD\" > notes.md\n\n      - uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02 # v4.6.2\n        with:\n          name: release-${{ needs.prepare.outputs.tag }}\n          path: |",
             "tools/release/pack.sh \"$V\" \"$LINUX_ART\" \"$WIN_ART\" && gh release create x\n\n      - name: Notes\n        run: tools/release/notes.sh \"$TAG\" \"$SHA\" \"$PREV\" \"$BUILD\" > notes.md\n\n      - uses: actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02 # v4.6.2\n        with:\n          name: release-${{ needs.prepare.outputs.tag }}\n          path: |"),
         "job pack: contains the publish command"),
    case("pack uploads the downloads", True,
         sub("deploy.yml", "tools/release/downloads.sh check", 'tools/release/downloads.sh publish "$V"'),
         "job pack: contains the publish command"),
    case("the downloads are uploaded before the live-build check", True,
         sub("deploy.yml", "      - name: Not superseded, and",
             '      - run: tools/release/downloads.sh publish "$V"\n\n      - name: Not superseded, and'),
         "--live-build before the publish"),
    case("the rehearsal reads the downloads bucket's key", True,
         sub("deploy.yml", "      CTX: kind-sa-rehearsal", "      CTX: kind-sa-rehearsal\n      X: ${{ secrets.R2_SECRET_ACCESS_KEY }}"),
         "job rehearse: references ['secrets.R2_SECRET_ACCESS_KEY']"),
    case("ci.yml uploads to the downloads bucket", True,
         sub("ci.yml", "      - run: go vet ./...", "      - run: go vet ./...\n      - run: vpk upload s3 -o x"), "ci.yml: contains upload to the downloads bucket"),
    case("another job may ask for signatures", True,
         sub("deploy.yml", "      contents: write  # tags and publishes", "      contents: write  # tags and publishes\n      id-token: write"),
         "job release: permissions must be"),
    case("release: missing needs deploy", True,
         sub("deploy.yml", REL_HEAD, REL_HEAD.replace("needs: [prepare, deploy]", "needs: [prepare]")), "job release: needs must be"),
    case("release-rehearsal: missing needs rehearse", True,
         sub("deploy.yml", "    needs: [prepare, rehearse]", "    needs: [prepare]"), "job release-rehearsal: needs must be"),
    case("deploy leaves the production environment", True,
         sub("deploy.yml", "    environment:\n      name: production\n      url: https://api", "    environment:\n      name: staging\n      url: https://api"), "job deploy: environment must be"),
    case("release without environment", True,
         sub("deploy.yml", "    environment:\n      name: production-release\n      url: https://github.com", "    x-env:\n      name: production-release\n      url: https://github.com"), "job release: environment must be"),
    case("an extra job in deploy.yml", True, lambda d: (d / "deploy.yml").write_text((d / "deploy.yml").read_text() + EXTRA_JOB), "unexpected job sneaky"),
    case("strict re-check reordered after the first production write", True, move_strict_after_login, "lacks a strict"),
    case("production deploy drops the strict re-check", True,
         sub("deploy.yml", '          tools/release/resolve-candidate.sh "$RUN_ID" "$SHA" > /dev/null\n', "          true\n"), "lacks a strict"),
    case("production deploy re-checks with --rehearsal", True,
         sub("deploy.yml", '          tools/release/resolve-candidate.sh "$RUN_ID" "$SHA" > /dev/null\n',
             '          tools/release/resolve-candidate.sh --rehearsal "$RUN_ID" "$SHA" > /dev/null\n'), "--rehearsal"),
    case("deploy drops the not-superseded check", True,
         sub("deploy.yml", '        run: tools/release/check-not-superseded.sh "$V"\n\n      - name: Candidate', '        run: true\n\n      - name: Candidate'), "lacks check-not-superseded"),
    case("release drops the live-build check", True,
         sub("deploy.yml", 'tools/release/check-not-superseded.sh "$V" --live-build "$BUILD"', "true"), "--live-build before the publish"),
    case("release job resolves with --rehearsal", True,
         sub("deploy.yml", "      - name: Not superseded, and",
             "      - run: tools/release/resolve-candidate.sh --rehearsal 1 x\n\n      - name: Not superseded, and"),
         "job release: is a production job but runs the resolver with --rehearsal"),
    case("release reads a secret other than its tag token", True,
         sub("deploy.yml", "secrets.RELEASE_TAG_TOKEN || github.token", "secrets.TS_OAUTH_SECRET || github.token"), "job release: references"),
    case("the rehearsal reads a secret", True,
         sub("deploy.yml", "      CTX: kind-sa-rehearsal", "      CTX: kind-sa-rehearsal\n      X: ${{ secrets.TS_OAUTH_SECRET }}"), "job rehearse"),
    case("the rehearsal gets write permission", True,
         sub("deploy.yml", "  rehearse:\n    needs: [prepare]\n    if: inputs.target == 'rehearsal'\n    runs-on: ubuntu-latest\n    permissions:\n      contents: read",
             "  rehearse:\n    needs: [prepare]\n    if: inputs.target == 'rehearsal'\n    runs-on: ubuntu-latest\n    permissions:\n      contents: write"), "job rehearse: permissions"),
    case("deploy: baseline step removed", True,
         sub("deploy.yml", '        run: tools/release/baseline.sh --namespace space-adventure --out "$RUNNER_TEMP/baseline.tsv" --may-create "$HOSTS" server alloy\n',
             "        run: true\n"), "job deploy: baseline.sh must run before"),
    case("deploy: baseline moved after the apply", True, move_baseline_after_apply, "job deploy: baseline.sh must run before"),
    case("deploy: the single host is not stopped before the mesh starts", True,
         sub("deploy.yml", "          tools/release/hosts.sh --namespace space-adventure prepare $HOSTS\n", "          true\n"), "job deploy: hosts.sh prepare"),
    case("rehearse: nor in the rehearsal", True,
         sub("deploy.yml", 'tools/release/hosts.sh --context "$CTX" --namespace space-adventure prepare $HOSTS', "true"), "job rehearse: hosts.sh prepare"),
    case("rehearse: baseline after set image", True, move_rehearse_baseline, "job rehearse: baseline.sh must run before"),
    case("deploy: smoke without --baseline", True,
         sub("deploy.yml", '          tools/release/smoke.sh --namespace space-adventure --expect "$TAG" --hosts "$HOSTS" \\\n            --baseline "$RUNNER_TEMP/baseline.tsv" --applied "$RUNNER_TEMP/applied.tsv" --applied-image "$IMG:$TAG"',
             '          tools/release/smoke.sh --namespace space-adventure --expect "$TAG"'), "calls tools/release/smoke.sh without --baseline"),
    case("deploy: smoke without --applied", True,
         sub("deploy.yml", '--baseline "$RUNNER_TEMP/baseline.tsv" --applied "$RUNNER_TEMP/applied.tsv" --applied-image "$IMG:$TAG"',
             '--baseline "$RUNNER_TEMP/baseline.tsv" --applied-image "$IMG:$TAG"'), "without --baseline, --applied and --applied-image"),
    case("deploy: applied record removed", True,
         sub("deploy.yml", '          tools/release/baseline.sh --namespace space-adventure --after-apply \\\n',
             "          true \\\n"), "job deploy: the applied record"),
    case("deploy: raw kubectl apply -k instead of apply.sh", True,
         sub("deploy.yml", DEP_APPLY, "          cd candidate/deploy/prod && kubectl apply -k .\n"), "writes with raw kubectl"),
    case("rehearse: raw kubectl set image instead of apply.sh", True,
         sub("deploy.yml", REH_SET, '          kubectl --context "$CTX" -n space-adventure set image deploy/server server="$LOCAL_IMG:$TAG"\n'), "writes with raw kubectl"),
    case("deploy: a raw kubectl rollout restart slipped in", True,
         sub("deploy.yml", DEP_APPLY, DEP_APPLY + "          kubectl -n space-adventure rollout restart deploy/server\n"), "writes with raw kubectl"),
    case("deploy: apply.sh without --response", True,
         sub("deploy.yml", DEP_APPLY, DEP_APPLY.replace('--response "$RUNNER_TEMP/response.tsv" ', "")), "apply.sh without --response"),
    case("rehearse: applied record reads another response file", True,
         sub("deploy.yml", REH_APPLIED, REH_APPLIED.replace("response.tsv", "other.tsv")), "must read the response file apply.sh wrote"),
    case("rehearse: applied record moved after rollout.sh", True, move(REH_APPLIED, AFTER_SMOKE), "job rehearse: the applied record"),
    case("rehearse: rollout without --applied-image", True,
         sub("deploy.yml", '            "${images[@]}" --applied-image "server=$LOCAL_IMG:$TAG" $HOSTS server',
             '            server'), "calls tools/release/rollout.sh without --baseline"),
    case("rehearse: no-op safety step removed", True,
         sub("deploy.yml", "        if: inputs.fail_smoke == false\n", "        if: inputs.fail_smoke == true\n"), "lacks the no-op safety step"),
    case("deploy: the test-only undo pause hook is set", True,
         sub("deploy.yml", "      CTX: kind-sa-rehearsal", "      CTX: kind-sa-rehearsal\n      RELEASE_TEST_PAUSE_BEFORE_UNDO: '30'"), "RELEASE_TEST_PAUSE_BEFORE_UNDO"),
    case("ci.yml sets the test-only hook", True,
         lambda d: (d / "ci.yml").write_text((d / "ci.yml").read_text() + "\n# RELEASE_TEST_PAUSE_BEFORE_UNDO\n"), "test-only hook"),
    case("the image tag is written without quotes", True,
         sub("deploy.yml", 'newTag: "$TAG"', "newTag: $TAG"), "job deploy: newTag must be quoted"),
    case("deploy: the updates' key is not proved first", True,
         sub("deploy.yml", "run: tools/release/update-signature.py key", "run: 'true'"), "lacks update-signature.py key"),
    case("deploy: signs before the smoke", True,
         lambda d: (sub("deploy.yml", "run: tools/release/update-signature.py sign", "run: 'true'")(d),
                    sub("deploy.yml", "run: tools/release/update-signature.py key",
                        "run: tools/release/update-signature.py key && tools/release/update-signature.py sign")(d)), "after smoke.sh"),
    case("pack: reads the updates' key", True,
         sub("deploy.yml", "      WIN_ART: ", "      K: ${{ secrets.UPDATE_SIGNING_KEY }}\n      WIN_ART: "), "job pack: references ['secrets.UPDATE_SIGNING_KEY']"),
    case("another workflow reads the updates' key", True,
         write("x.yml", "on: push\njobs:\n  a:\n    environment: production\n    steps:\n      - run: x\n        env:\n          K: ${{ secrets.UPDATE_SIGNING_KEY }}\n"),
         "the key that signs the updates"),
    case("deploy.yml names an action by its tag", True,
         sub("deploy.yml", "tailscale/github-action@6cae46e2d796f265265cfcf628b72a32b4d7cade", "tailscale/github-action@v3"),
         "tailscale/github-action@v3 is not pinned"),
    case("ci.yml names an action by a branch", True,
         sub("ci.yml", "      - run: go vet ./...", "      - run: go vet ./...\n      - uses: a/b@main"), "a/b@main is not pinned"),
    case("ci.yml drops its permissions", True,
         sub("ci.yml", "permissions:\n  contents: read\n\njobs:", "jobs:"), "ci.yml: top-level permissions"),
    case("ci.yml: a job may write", True,
         sub("ci.yml", "    permissions:\n      contents: read\n", "    permissions:\n      id-token: write\n"), "job changes: has a write permission"),
    case("ci.yml: a job names an environment", True,
         sub("ci.yml", "  release-guard:\n", "  release-guard:\n    environment: production-release\n"), "job release-guard: names an environment"),
    case("ci.yml reads all secrets at once", True,
         sub("ci.yml", "      - run: go vet ./...", "      - run: go vet ./...\n      - run: echo '${{ toJSON(secrets) }}'"), "ci.yml: reads a secret"),
    case("ci.yml runs on pull_request_target", True,
         sub("ci.yml", "\n  pull_request:\n", "\n  pull_request_target:\n"), "pull_request_target"),
    case("top-level write-all", True, sub("deploy.yml", "permissions: {}", "permissions: write-all"), "top-level permissions"),
]
print(f"check-triggers: {sum(results)}/{len(results)} cases pass")
sys.exit(0 if all(results) else 1)
