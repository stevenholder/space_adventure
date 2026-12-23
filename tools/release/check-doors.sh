#!/usr/bin/env bash
# The public names must work before clients that depend on them are
# published (deploy.yml, release job). Read-only; run it by hand any time.
set -uo pipefail
SITE=${SITE:-https://sunwarddivide.com} WWW=${WWW:-https://www.sunwarddivide.com} API=${API:-https://api.sunwarddivide.com}

# code <url> [curl args]: "<status> <redirect target>"
code() { local u=$1; shift; curl -sS -o /dev/null --max-time 5 -w '%{http_code} %{redirect_url}' "$@" "$u" 2>/dev/null; }
upgrade=(--http1.1 -H 'Connection: Upgrade' -H 'Upgrade: websocket'
  -H 'Sec-WebSocket-Version: 13' -H 'Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==')

check() {
  bad=()
  [ "$(code "$SITE/")" = "200 " ] || bad+=("$SITE/ is not 200")
  [ "$(code "$WWW/")" = "301 $SITE/" ] || bad+=("$WWW/ does not redirect to $SITE/")
  [ "$(code "$API/")" = "301 $SITE/" ] || bad+=("$API/ does not redirect to $SITE/")
  [ "$(code "$API/api/stats")" = "200 " ] || bad+=("$API/api/stats is not 200")
  # The socket stays open after 101, so curl ends on its own timeout.
  case "$(code "$API/ws" "${upgrade[@]}" --max-time 3)" in 101*) ;; *) bad+=("$API/ws does not upgrade") ;; esac
  [ ${#bad[@]} -eq 0 ]
}

for try in 1 2 3 4 5 6; do
  if check; then echo "public doors answer: $SITE, $WWW, $API"; exit 0; fi
  [ "$try" = 6 ] || sleep "${RETRY_SLEEP:-5}"
done
printf 'check-doors: %s\n' "${bad[@]}" >&2
[ -n "${GITHUB_ACTIONS:-}" ] && echo "::error title=public doors::${bad[*]}" >&2
exit 1
