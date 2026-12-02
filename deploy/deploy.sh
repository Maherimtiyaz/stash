#!/bin/sh
# Pulls the latest main and rebuilds only what changed since the last deploy.
#
#   deploy/deploy.sh            # auto: waitlist/ changed -> waitlist only; anything else -> product only
#   deploy/deploy.sh waitlist   # force one service
#   deploy/deploy.sh product
#   deploy/deploy.sh all
#
# The last deployed commit of each service is kept in deploy/.deployed/ (git-ignored).
set -eu
cd "$(dirname "$0")/.."
C="docker compose -f deploy/docker-compose.yml"
STATE=deploy/.deployed
mkdir -p "$STATE"

git pull --ff-only
head=$(git rev-parse HEAD)

# Did anything in these paths change since this service was last deployed? (Unknown = yes.)
changed() {
  service=$1; shift
  last=$(cat "$STATE/$service" 2>/dev/null || true)
  [ -n "$last" ] && git cat-file -e "$last^{commit}" 2>/dev/null || return 0
  [ -n "$(git diff --name-only "$last" "$head" -- "$@")" ]
}

# What each service is built from. Docs, the film and CI don't need a deploy.
PRODUCT_PATHS=". :(exclude)waitlist :(exclude)deploy :(exclude).github :(exclude)*.md"
WAITLIST_PATHS="waitlist :(exclude)waitlist/tests :(exclude)waitlist/*.md"

target=${1:-auto}
product=no; waitlist=no
case "$target" in
  all) product=yes; waitlist=yes ;;
  product) product=yes ;;
  waitlist) waitlist=yes ;;
  auto)
    # shellcheck disable=SC2086
    changed product $PRODUCT_PATHS && product=yes
    # shellcheck disable=SC2086
    changed waitlist $WAITLIST_PATHS && waitlist=yes ;;
  *) echo "usage: deploy/deploy.sh [auto|product|waitlist|all]" >&2; exit 2 ;;
esac

# The database first: started on the first deploy, left alone after that.
$C up -d --no-build --wait postgres

if [ "$product" = yes ]; then
  echo "== product: rebuilding"
  $C up -d --build --no-deps stash
  echo "$head" > "$STATE/product"
fi
if [ "$waitlist" = yes ]; then
  echo "== waitlist: rebuilding"
  $C up -d --build --no-deps waitlist
  echo "$head" > "$STATE/waitlist"
fi
# Caddy: started on the first deploy; reloaded when its routes change (the file is mounted, not built).
$C up -d --no-build --no-deps caddy
if changed edge deploy/Caddyfile; then
  echo "== caddy: reloading routes"
  $C exec -T caddy caddy reload --config /etc/caddy/Caddyfile
fi
echo "$head" > "$STATE/edge"
[ "$product$waitlist" = nono ] && echo "== nothing to rebuild since the last deploy"
echo "== done at $(git rev-parse --short HEAD). If you changed deploy/docker-compose.yml itself, run: deploy/deploy.sh all"
