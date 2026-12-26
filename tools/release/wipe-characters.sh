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
# Order: stop the game, the gateway and every host of the mesh (its players are warned and saved; a running one
# would write its characters back) -> back up and check the backup -> delete
# in one transaction -> start the server again, also when a step failed.
# Do not run it while a release is running.
#
# Deleted: player (bags, equipment, credits, skills, missions, looks),
# structure (buildings, chests, machines, banks), vehicle (ships and rovers
# with their holds, from migration 014 on), training, parties, crossings and
# grants of the mesh (from migration 012 on).
# Kept: account, web_session, item uid numbers (never reused), and what the
# server notes about itself (KEPT below).
# A table that is in neither list stops the script before it changes anything:
# a migration added it, and somebody has to say which list it belongs in.
set -euo pipefail

WIPED='freight_move freight_lot market_trade market_lot player structure training vehicle mesh_party mesh_inbox mesh_transfer'
KEPT='account web_session schema_version conversion mesh_host mesh_place'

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

tables=$(sql -c "SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY 1")
[ -n "$tables" ] || { echo "wipe: this database has no tables" >&2; exit 1; }
for t in $tables; do
  case " $WIPED $KEPT " in
    *" $t "*) ;;
    *) echo "wipe: table $t is not known here: add it to WIPED or KEPT in this script first; nothing changed" >&2; exit 1 ;;
  esac
done
VEHICLES=0 # an older database has no such table
grep -qx vehicle <<<"$tables" && VEHICLES='(SELECT count(*) FROM vehicle)'

counts() { sql -c "SELECT (SELECT count(*) FROM player), (SELECT count(*) FROM structure), $VEHICLES, (SELECT count(*) FROM training), (SELECT count(*) FROM account)"; }
show() { IFS='|' read -r P S V T A <<<"$1"; echo "$P characters, $S buildings/holds/banks, $V vehicles, $T training records; $A accounts (kept)"; }

now=$(counts)
echo "in $CTX/$NS: $(show "$now")"
if [ -z "$EXPECT" ]; then
  echo "Nothing changed. To delete the characters, add: --yes-delete ${now%%|*}"
  exit 0
fi
[ "$EXPECT" = "${now%%|*}" ] || { echo "wipe: you confirmed $EXPECT characters but there are ${now%%|*}; nothing changed" >&2; exit 1; }

# The gateway or a single host, and the mesh's hosts (docs/SERVER-MESH.md).
GAME='app.kubernetes.io/name in (server, sector)'
odd=$(k get deploy -l "$GAME" -o jsonpath='{range .items[*]}{.metadata.name}={.spec.replicas}{"\n"}{end}' | grep -v '=1$' || true)
[ -z "$odd" ] || { echo "wipe: replicas are not 1: $odd: is a release or a repair under way? Nothing changed" >&2; exit 1; }
start() {
  echo "starting the server"
  k scale deploy -l "$GAME" --replicas=1 && k rollout status deploy -l "$GAME" --timeout=180s ||
    echo "wipe: THE SERVER IS NOT UP. Look at it, then: kubectl --context $CTX -n $NS scale deploy -l '$GAME' --replicas=1" >&2
}
trap start EXIT
echo "stopping the server (players get their warning first)"
k scale deploy -l "$GAME" --replicas=0
# The pod itself, not the deployment's status: a terminating server still saves.
for _ in $(seq 120); do
  left=$(k get pods -l "$GAME" -o name)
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
# With the owners: restored by the superuser, the tables are the server's again.
db pg_dump "${PGARGS[@]}" >"$file"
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
  IF to_regclass('freight_lot') IS NOT NULL THEN
    DELETE FROM freight_move;
    DELETE FROM freight_lot;
  END IF;
  IF to_regclass('market_trade') IS NOT NULL THEN
    DELETE FROM market_trade;
  END IF;
  IF to_regclass('market_lot') IS NOT NULL THEN
    DELETE FROM market_lot;
  END IF;
  IF to_regclass('vehicle') IS NOT NULL THEN
    DELETE FROM vehicle;
  END IF;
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
[ "$after" = "0|0|0|0|${before##*|}" ] || { echo "wipe: not what was expected; restore from $file" >&2; exit 1; }
echo "done"
