#!/usr/bin/env bash
# The hosts of the server mesh around a release (docs/SERVER-MESH.md "In
# production"). Two servers that do not know of each other lose what players
# have (#257), so a release that goes from the single host to the mesh, or back,
# stops the one before it starts the other.
#
#   hosts.sh [--context c] [--namespace ns] names <kustomize-dir>
#       the host deployments (sector-*) a candidate has, on one line; empty for
#       a candidate from before the mesh
#   hosts.sh ... prepare [<host>...]
#       before baseline.sh, with the candidate's hosts: makes the secret that
#       gateway and hosts share if there is none, and
#         single host now, mesh wanted:  stops the single host
#         mesh now, single host wanted:  stops the gateway, then every host
#         otherwise:                     changes nothing
#   hosts.sh ... resume
#       after a failure: starts again whatever `prepare` stopped and the
#       cluster's `server` still needs. Changes nothing that runs
#   hosts.sh ... prune [<host>...]
#       after the smoke: deletes stopped hosts the candidate does not have
#
# "Stopped" is replicas 0 with every pod gone: a pod that is still stopping
# still saves.
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
# shellcheck source=tools/release/lib-deploy.sh
. "$HERE/lib-deploy.sh"

GONE_TRIES=${GONE_TRIES:-150} # x READ_SLEEP: longer than terminationGracePeriodSeconds
usage() { echo "usage: $0 [--context c] [--namespace ns] names <dir> | prepare [host...] | resume | prune [host...]" >&2; exit 2; }
fail() { echo "::error::hosts: $1"; exit 1; }
while [ $# -gt 0 ]; do
  case "$1" in
    --context) CONTEXT=$2; shift 2 ;;
    --namespace) NS=$2; shift 2 ;;
    -*) usage ;;
    *) break ;;
  esac
done
[ $# -gt 0 ] || usage
cmd=$1; shift

# try <kubectl args>: a read, retried; its output, or non-zero.
try() {
  local out i
  for ((i = 1; i <= READ_TRIES; i++)); do
    if out=$(k "$@" 2>/dev/null); then printf '%s' "$out"; return 0; fi
    [ "$i" -lt "$READ_TRIES" ] && sleep "$READ_SLEEP"
  done
  return 1
}
# door: what deploy/server is now, "mesh" (the gateway) or "single".
door() {
  local env
  env=$(try get deploy/server -o 'jsonpath={.spec.template.spec.containers[0].env[*].name}') || return 1
  case " $env " in *" SA_GATEWAY_HOME "*) echo mesh ;; *) echo single ;; esac
}
running() { try get deploy -l app.kubernetes.io/name=sector -o 'jsonpath={range .items[*]}{.metadata.name}{"\n"}{end}'; }
replicas() { try get "deploy/$1" -o 'jsonpath={.spec.replicas}'; }
scale() { k patch "deploy/$1" -p "{\"spec\":{\"replicas\":$2}}" || fail "cannot scale deploy/$1 to $2"; }
gone() { # <label selector>: no such pod is left
  local i left
  for ((i = 1; i <= GONE_TRIES; i++)); do
    left=$(try get pods -l "$1" -o name) || fail "cannot list the pods of $1"
    [ -z "$left" ] && return 0
    sleep "$READ_SLEEP"
  done
  fail "still there: $left"
}
secret() {
  local err
  if err=$(k get secret mesh-secret -o name 2>&1); then return 0; fi
  [[ $err == *"(NotFound)"* ]] || fail "cannot read secret/mesh-secret: $err"
  # Never printed: it goes from the generator into the request.
  python3 -c 'import secrets; print(secrets.token_hex(32), end="")' |
    k create secret generic mesh-secret --from-file=SA_MESH_SECRET=/dev/stdin || fail "cannot make secret/mesh-secret"
}

case $cmd in
  names)
    [ $# = 1 ] || usage
    # The rendered manifests, so it is what `apply -k` will write.
    out=$(kubectl kustomize "$1") || fail "cannot render $1"
    awk '/^---/ { kind = "" } /^kind: / { kind = $2 }
         kind == "Deployment" && /^  name: sector-/ { print $2 }' <<<"$out" | paste -sd' ' - ;;
  prepare)
    was=$(door) || fail "cannot read deploy/server: nothing changed"
    [ $# -eq 0 ] || secret
    if [ "$was" = single ] && [ $# -gt 0 ]; then
      echo "from the single host to the mesh: stopping the single host (its players are warned and saved first)"
      scale server 0
      gone app.kubernetes.io/name=server
    elif [ "$was" = mesh ] && [ $# -eq 0 ]; then
      echo "from the mesh back to a single host: stopping the gateway and every host"
      hosts=$(running) || fail "cannot list the hosts: nothing changed"
      scale server 0
      for h in $hosts; do scale "$h" 0; done
      gone app.kubernetes.io/name=server
      gone app.kubernetes.io/name=sector
    else
      echo "deploy/server is ${was}, as the candidate's: nothing to stop"
    fi ;;
  resume)
    was=$(door) || fail "cannot read deploy/server: look at it by hand (RUNBOOK \"What the cluster is running\")"
    if [ "$was" = mesh ]; then
      hosts=$(running) || fail "cannot list the hosts"
      for h in $hosts; do
        n=$(replicas "$h") || fail "cannot read deploy/$h"
        [ "$n" != 0 ] || scale "$h" 1
      done
    fi
    n=$(replicas server) || fail "cannot read deploy/server"
    [ "$n" != 0 ] || scale server 1
    echo "deploy/server is $was and wanted" ;;
  prune)
    hosts=$(running) || fail "cannot list the hosts"
    for h in $hosts; do
      [[ " $* " == *" $h "* ]] && continue
      n=$(replicas "$h") || fail "cannot read deploy/$h"
      if [ "$n" = 0 ]; then k delete "deploy/$h" || fail "cannot delete deploy/$h"
      else echo "::warning::deploy/$h is not the candidate's and still runs"; fi
    done ;;
  *) usage ;;
esac
