#!/usr/bin/env bash
# Offline test of a release with several deployments (hosts.sh, and what
# baseline.sh, apply.sh, rollout.sh and smoke.sh do with the mesh's hosts),
# against a stub `kubectl` with a small cluster in a JSON file.
# test_rollout_smoke.sh has the undo rule itself, for one deployment.
#
#   tools/release/test_hosts.sh     (exit 0 = all cases pass)
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
mkdir "$T/bin"
cat >"$T/bin/kubectl" <<'EOF'
#!/usr/bin/env python3
"""Stub. The cluster is $STUB: {"deploys": {name: {uid gen rv rev image env
replicas history managers}}, "secret": bool, "want": what `apply -k` writes,
"fail": [deployments whose rollout times out], "wrong": [ones that serve another
build], "touch": [ones somebody restarts after our apply], "log": [writes]}."""
import json, os, re, sys
p = os.environ["STUB"]
c = json.load(open(p))
a, args, ns = sys.argv[1:], [], ""
while a:
    if a[0] in ("-n", "--context"):
        a = a[2:]
    else:
        args.append(a.pop(0))
D, line = c["deploys"], " ".join(args)
def done(text="", code=0, err=""):
    json.dump(c, open(p, "w"))
    if text: print(text)
    if err: print(err, file=sys.stderr)
    sys.exit(code)
def log(s): c["log"].append(s)
def missing(d): done(code=1, err=f'Error from server (NotFound): deployments.apps "{d}" not found')
def template(image, env, extra=None):
    return {"metadata": {"labels": {}}, "spec": {"containers": [{"name": "server", "image": image, "env": [{"name": e} for e in env]}]}}
def obj(n):
    d = D[n]
    return {"kind": "Deployment", "metadata": {"name": n, "uid": d["uid"], "generation": d["gen"], "resourceVersion": str(d["rv"]),
            "annotations": {"deployment.kubernetes.io/revision": str(d["rev"])}, "managedFields": d.get("managed", [])},
            "spec": {"replicas": d["replicas"], "template": d["tpl"]}, "status": {"observedGeneration": d["gen"]}}
def newtpl(n, tpl):
    d = D[n]; d["tpl"] = tpl; d["rev"] += 1; d["gen"] += 1; d["rv"] += 1; d["history"][str(d["rev"])] = tpl
def restart(n):
    t = json.loads(json.dumps(D[n]["tpl"])); t["metadata"]["restarted"] = "by-other"; newtpl(n, t)
m = re.match(r"get deploy/(\S+)", line)
if m:
    n = m[1]
    if n not in D: missing(n)
    o, d = obj(n), D[n]
    if "-o json " in line + " " and "jsonpath" not in line: done(json.dumps(o))
    if "-o name" in line: done(f"deployment.apps/{n}")
    img = d["tpl"]["spec"]["containers"][0]["image"]
    if "env[*]" in line: done(" ".join(e["name"] for e in d["tpl"]["spec"]["containers"][0]["env"]))
    if "spec.replicas" in line: done(str(d["replicas"]))
    if "observedGeneration" in line: done(f"{d['rev']}\t{d['gen']}\t{d['gen']}\t{img}")
    if "{.metadata.resourceVersion}" in line: done(str(d["rv"]))
    done(f"{d['rev']}\t{d['gen']}\t{img}")
if line.startswith("get deploy -l"): done("\n".join(n for n in D if n.startswith("sector-")))
if line.startswith("get pods -l") and "-o name" in line:
    who = line.split("=")[1].split()[0]
    done("\n".join(f"pod/{n}-x" for n in D if D[n]["replicas"] and (n == who or n.startswith(who + "-"))))
if line.startswith("get rs"):
    if "json" not in line: done("(rs)")
    done(json.dumps({"items": [{"metadata": {"name": f"{n}-h{r}", "annotations": {"deployment.kubernetes.io/revision": r}, "ownerReferences": [{"uid": d["uid"]}]},
                                "spec": {"template": t}} for n, d in D.items() for r, t in d["history"].items()]}))
if line.startswith("get pods") or line.startswith("rollout history"): done("(stub)")
if line.startswith("get secret"):
    done("secret/mesh-secret") if c["secret"] else done(code=1, err='Error from server (NotFound): secrets "mesh-secret" not found')
if line.startswith("create secret"):
    v = sys.stdin.read()
    if not re.fullmatch(r"[0-9a-f]{64}", v): done(code=1, err="bad secret")
    c["secret"] = True; log("secret"); done("secret/mesh-secret created")
m = re.match(r"rollout status deploy/(\S+)", line)
if m: done(code=1, err="error: timed out waiting for the condition") if m[1] in c["fail"] and "undone" not in D[m[1]] else done("rolled out")
if line.startswith("apply -k"):
    who = [x.split("=")[1] for x in args if x.startswith("--field-manager=")][0]
    items = []
    for n, (img, env) in c["want"].items():
        t = template(img, env); mine = True
        if n not in D:
            D[n] = {"uid": "u-" + n, "gen": 1, "rv": 1, "rev": 1, "replicas": 1, "tpl": t, "history": {"1": t}}
        elif D[n]["tpl"] != t:
            newtpl(n, t); D[n]["replicas"] = 1
        else: mine = False
        o = obj(n); o["metadata"]["managedFields"] = [{"manager": who, "fieldsV1": {"f:spec": {"f:template": {}}}}] if mine else []
        items.append(o); log(f"apply {n}")
    for n in c["touch"]: restart(n)
    done(json.dumps({"kind": "List", "items": items}))
m = re.match(r"patch deploy/(\S+) -p (.*)", line)
if m:
    r = json.loads(m[2])["spec"]["replicas"]; d = D[m[1]]; d["replicas"] = r; d["gen"] += 1; d["rv"] += 1; log(f"scale {m[1]} {r}"); done("patched")
m = re.match(r"patch deploy/(\S+) --type=json --patch-file (\S+)", line)
if m:
    n, ops = m[1], json.load(open(m[2]))
    if ops[0]["value"] != str(D[n]["rv"]): done(code=1, err="Conflict")
    newtpl(n, ops[1]["value"]); D[n]["undone"] = 1; log(f"undo {n}"); done("patched")
m = re.match(r"delete --raw \S+/deployments/(\S+) -f (\S+)", line)
if m:
    n, pre = m[1], json.load(open(m[2]))["preconditions"]
    if pre != {"uid": D[n]["uid"], "resourceVersion": str(D[n]["rv"])}: done(code=1, err="Conflict")
    del D[n]; log(f"delete {n}"); done("{}")
m = re.match(r"delete deploy/(\S+)", line)
if m: del D[m[1]]; log(f"prune {m[1]}"); done("deleted")
m = re.search(r"^run .*http://([^:]+):8080/version", line)
if m: done("wrong00" if m[1] in c["wrong"] else D[m[1]]["tpl"]["spec"]["containers"][0]["image"].split(":")[1])
done(code=9, err="stub: unexpected: " + line)
EOF
chmod +x "$T/bin/kubectl"
export PATH="$T/bin:$PATH" STUB=$T/cluster.json READ_SLEEP=0 SETTLE_SLEEP=0 SETTLE_TRIES=3 GONE_TRIES=3 GITHUB_ACTIONS=""
HOSTS="sector-haven sector-space"
B=$T/b A=$T/a R=$T/r fails=0

# cluster <single|mesh> <image of what runs> <want: single|mesh> [json members]
cluster() {
  rm -f "$B" "$A" "$R"
  python3 - "$@" >"$STUB" <<'PY'
import json, sys
was, img, want, extra = sys.argv[1], sys.argv[2], sys.argv[3], json.loads(sys.argv[4] if len(sys.argv) > 4 else "{}")
def shape(kind, image):
    if kind == "single": return {"server": (image, ["DATABASE_URL"])}
    return {"sector-haven": (image, ["SA_MESH"]), "sector-space": (image, ["SA_MESH"]), "server": (image, ["DATABASE_URL", "SA_GATEWAY_HOME"])}
c = {"deploys": {}, "secret": was == "mesh", "want": shape(want, "x/s:new"), "fail": [], "wrong": [], "touch": [], "log": []}
for n, (i, env) in shape(was, img).items():
    t = {"metadata": {"labels": {}}, "spec": {"containers": [{"name": "server", "image": i, "env": [{"name": e} for e in env]}]}}
    c["deploys"][n] = {"uid": "u-" + n, "gen": 3, "rv": 10, "rev": 2, "replicas": 1, "tpl": t, "history": {"2": t}}
c.update(extra)
print(json.dumps(c))
PY
}
now() { python3 -c '
import json, os
c = json.load(open(os.environ["STUB"]))
print(" ".join("%s=%s/%d" % (n, d["tpl"]["spec"]["containers"][0]["image"].split(":")[1], d["replicas"]) for n, d in sorted(c["deploys"].items())))'; }
writes() { python3 -c 'import json, os; print(", ".join(json.load(open(os.environ["STUB"]))["log"]))'; }
# release <hosts>: the workflow's steps in its order; the smoke's or rollout's exit code
release() {
  local hosts=$1 imgs=() h
  # shellcheck disable=SC2086
  "$HERE/hosts.sh" prepare $hosts || return 90
  "$HERE/baseline.sh" --out "$B" --may-create "$hosts" server || return 91
  # shellcheck disable=SC2086
  "$HERE/apply.sh" --response "$R" --kustomize x $hosts server || return 92
  # shellcheck disable=SC2086
  "$HERE/baseline.sh" --after-apply --baseline "$B" --response "$R" --out "$A" $hosts server
  for h in $hosts server; do imgs+=(--applied-image "$h=x/s:new"); done
  # shellcheck disable=SC2086
  "$HERE/rollout.sh" --timeout 5s --baseline "$B" --applied "$A" "${imgs[@]}" $hosts server || return
  "$HERE/smoke.sh" --expect new --hosts "$hosts" --baseline "$B" --applied "$A" --applied-image x/s:new
}
check() { # name, want exit, want cluster, want writes (a pattern), hosts
  local out rc
  out=$(release "$5" 2>&1); rc=$?
  if [ $rc -ne 0 ]; then out+=$("$HERE/hosts.sh" resume 2>&1)
  else
    # shellcheck disable=SC2086
    out+=$("$HERE/hosts.sh" prune $5 2>&1)
  fi
  # shellcheck disable=SC2053  # $4 is a pattern
  if [ $rc = "$2" ] && [ "$(now)" = "$3" ] && [[ "$(writes)" == $4 ]] && ! grep -Eq '[0-9a-f]{64}' <<<"$out"; then echo "ok   $1"
  else echo "FAIL $1: exit $rc (want $2), cluster $(now), writes $(writes)"; printf '     %s\n' "$out"; fails=$((fails + 1)); fi
}

cluster single x/s:old mesh
check "first mesh: the secret, the single host stops, then everything starts" 0 "sector-haven=new/1 sector-space=new/1 server=new/1" \
  "secret, scale server 0, apply sector-haven, apply sector-space, apply server" "$HOSTS"
cluster single x/s:old mesh '{"fail": ["sector-space"]}'
check "first mesh, a host does not start: the hosts go, then the single host is back" 1 "server=old/1" "*delete sector-haven, delete sector-space, undo server" "$HOSTS"
cluster single x/s:old mesh '{"wrong": ["server"]}'
check "first mesh, the smoke fails: the same" 1 "server=old/1" "*delete sector-haven, delete sector-space, undo server" "$HOSTS"
cluster single x/s:old mesh '{"wrong": ["sector-haven"], "touch": ["sector-space"]}'
check "first mesh, somebody changed a host: it stays, and so does the gateway" 4 "sector-space=new/1 server=new/1" "*delete sector-haven" "$HOSTS"
cluster mesh x/s:old mesh
check "mesh to mesh: nothing is stopped by hand" 0 "sector-haven=new/1 sector-space=new/1 server=new/1" "apply sector-haven, apply sector-space, apply server" "$HOSTS"
cluster mesh x/s:old mesh '{"wrong": ["server"]}'
check "mesh to mesh, the smoke fails: all of them go back" 1 "sector-haven=old/1 sector-space=old/1 server=old/1" "*undo sector-haven, undo sector-space, undo server" "$HOSTS"
cluster mesh x/s:new mesh '{"wrong": ["server"]}'
check "the same build again, the smoke fails: nothing to undo" 4 "sector-haven=new/1 sector-space=new/1 server=new/1" "apply sector-haven, apply sector-space, apply server" "$HOSTS"
cluster mesh x/s:old single
check "back to a candidate without the mesh: gateway and hosts stop first" 0 "server=new/1" \
  "scale server 0, scale sector-haven 0, scale sector-space 0, apply server, prune sector-haven, prune sector-space" ""
cluster mesh x/s:old single '{"fail": ["server"]}'
check "... and that fails: the mesh is back" 1 "sector-haven=old/1 sector-space=old/1 server=old/1" "*undo server, scale sector-haven 1, scale sector-space 1" ""
cluster single x/s:old mesh
"$HERE/hosts.sh" prepare sector-haven >/dev/null && "$HERE/hosts.sh" resume >/dev/null
if [ "$(now)" = "server=old/1" ]; then echo "ok   stopped, but nothing applied: resume starts the single host"; else echo "FAIL resume: $(now)"; fails=$((fails + 1)); fi

if [ $fails = 0 ]; then echo "hosts: all cases pass"; else echo "hosts: $fails case(s) FAILED"; exit 1; fi
