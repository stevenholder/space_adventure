#!/usr/bin/env bash
# Delete every character and everything characters built or stored, and keep
# the accounts: people sign in as before and create a new character.
# IRREVERSIBLE except by restoring the backup it takes. A person runs it, on
# the owner's word; no workflow calls it.
#
#   tools/release/wipe-characters.sh --context <ctx> --backup-dir <dir>
#       shows what would go and changes nothing
#   ... --yes-delete <n>
#       deletes, if there are exactly <n> characters (the count it showed)
#
# Order: stop the server (its players are warned and saved; a running one
# would write its characters back) -> back up and check the backup -> delete
# in one transaction -> start the server again, also when a step failed.
# Do not run it while a release is running.
#
# Deleted: player (bags, equipment, credits, skills, missions, looks),
# structure (buildings, chests, machines, vehicle holds, banks), training,
# parties, crossings and grants of the mesh (from migration 012 on).
# Kept: account, web_session, item uid numbers (never reused).
set -euo pipefail

CTX='' NS=space-adventure DIR='' EXPECT=''
usage() { echo "usage: $0 --context <ctx> --backup-dir <dir> [--namespace <ns>] [--yes-delete <n>]" >&2; exit 2; }
while [ $# -gt 0 ]; do
  [ $# -ge 2 ] || usage
  case "$1" in
    --context) CTX=$2 ;;
    --namespace) NS=$2 ;;
    --backup-dir) DIR=$2 ;;
    --yes-delete) EXPECT=$2; [[ $EXPECT =~ ^[0-9]+$ ]] || usage ;;
    *) usage ;;
  esac
  shift 2
done
[ -n "$CTX" ] && [ -n "$DIR" ] || usage

k() { kubectl --context "$CTX" -n "$NS" "$@"; }

# Production runs CloudNativePG (a primary and a replica), kind one Postgres
# deployment.
primary=$(k get pods -l cnpg.io/cluster=space-db,cnpg.io/instanceRole=primary -o name)
if [ -n "$primary" ]; then
  [ "$(wc -l <<<"$primary")" -eq 1 ] || { echo "wipe: more than one primary: $primary" >&2; exit 1; }
  DB=$(k get cluster.postgresql.cnpg.io space-db -o jsonpath='{.spec.bootstrap.initdb.database}')
  db() { k exec -i "$primary" -c postgres -- "$@"; }
  PGARGS=(-U postgres -d "${DB:-app}")
else
  db() { k exec -i deploy/postgres -- "$@"; }
  PGARGS=(-U space -d space)
fi
sql() { db psql "${PGARGS[@]}" -X -q -At -v ON_ERROR_STOP=1 "$@"; }

counts() { sql -c "SELECT (SELECT count(*) FROM player), (SELECT count(*) FROM structure), (SELECT count(*) FROM training), (SELECT count(*) FROM account)"; }
show() { IFS='|' read -r P S T A <<<"$1"; echo "$P characters, $S buildings/holds/banks, $T training records; $A accounts (kept)"; }

now=$(counts)
echo "in $CTX/$NS: $(show "$now")"
if [ -z "$EXPECT" ]; then
  echo "Nothing changed. To delete the characters, add: --yes-delete ${now%%|*}"
  exit 0
fi
[ "$EXPECT" = "${now%%|*}" ] || { echo "wipe: you confirmed $EXPECT characters but there are ${now%%|*}; nothing changed" >&2; exit 1; }

replicas=$(k get deploy/server -o jsonpath='{.spec.replicas}')
[ "$replicas" = 1 ] || { echo "wipe: deploy/server wants $replicas replicas, not 1: is a release or a repair under way? Nothing changed" >&2; exit 1; }
start() {
  echo "starting the server"
  k scale deploy/server --replicas=1 && k rollout status deploy/server --timeout=180s ||
    echo "wipe: THE SERVER IS NOT UP. Look at it, then: kubectl --context $CTX -n $NS scale deploy/server --replicas=1" >&2
}
trap start EXIT
echo "stopping the server (players get their warning first)"
k scale deploy/server --replicas=0
# The pod itself, not the deployment's status: a terminating server still saves.
for _ in $(seq 120); do
  left=$(k get pods -l app.kubernetes.io/name=server -o name)
  [ -n "$left" ] || break
  sleep 1
done
[ -z "$left" ] || { echo "wipe: $left is still there after 120 s; nothing deleted" >&2; exit 1; }

# The numbers that count are the ones after the last save.
before=$(counts)
[ "${before%%|*}" = "$EXPECT" ] || { echo "wipe: now ${before%%|*} characters, you confirmed $EXPECT; nothing deleted" >&2; exit 1; }

umask 077 # it holds e-mail addresses and password hashes
mkdir -p "$DIR"
file=$DIR/before-wipe-$(date -u +%Y%m%dT%H%M%SZ).sql
db pg_dump "${PGARGS[@]}" --no-owner >"$file"
grep -q '^-- PostgreSQL database dump complete' "$file" || { echo "wipe: the backup is cut short; nothing deleted" >&2; exit 1; }
rows=$(awk '/^COPY public\.player /{on=1; next} on && /^\\\.$/{exit} on{n++} END{print n+0}' "$file")
[ "$rows" = "$EXPECT" ] || { echo "wipe: the backup holds $rows characters, not $EXPECT; nothing deleted" >&2; exit 1; }
echo "backup: $file ($rows characters)"

sql <<'SQL'
BEGIN;
DELETE FROM structure;
DELETE FROM training;
DELETE FROM player;
DO $$ BEGIN
  IF to_regclass('mesh_transfer') IS NOT NULL THEN
    DELETE FROM mesh_party;
    DELETE FROM mesh_inbox;
    DELETE FROM mesh_transfer;
  END IF;
END $$;
COMMIT;
SQL
after=$(counts)
echo "now: $(show "$after")"
[ "$after" = "0|0|0|${before##*|}" ] || { echo "wipe: not what was expected; restore from $file" >&2; exit 1; }
echo "done"
