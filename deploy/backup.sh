#!/bin/sh
# Dumps both databases (the product's and the waitlist's, which have separate lifecycles)
# while they run, keeping the last 14 days of each.
# Run daily from cron on the server (GO_LIVE.md step 3):
#   17 3 * * * /home/ubuntu/stash/deploy/backup.sh >> /home/ubuntu/stash-backup.log 2>&1
# Restore one with:
#   docker compose exec -T postgres pg_restore -U postgres --clean --if-exists -d stash < stash-YYYY-MM-DD.dump
set -eu
cd "$(dirname "$0")"

# Optional dead man's switch: with BACKUP_PING_URL in deploy/.env (e.g. a free healthchecks.io check),
# a good night pings it and a failed one pings ".../fail". If no ping arrives, that service alerts you.
ping=$(grep -E '^BACKUP_PING_URL=' .env 2>/dev/null | head -1 | cut -d= -f2- || true)
report() { [ -n "$ping" ] && curl -fsS -m 10 --retry 3 -o /dev/null "$ping$1" || true; }
trap 'report /fail' EXIT
mkdir -p "$HOME/stash-backups"
rm -f "$HOME"/stash-backups/*.part   # leftovers from a run that failed
stamp=$(date -u +%Y-%m-%d)

for db in stash stash_waitlist; do
  out="$HOME/stash-backups/$db-$stamp.dump"
  docker compose exec -T postgres pg_dump -U postgres --format=custom "$db" > "$out.part"
  mv "$out.part" "$out"
  echo "$(date -u) backed up $db to $(basename "$out")"
done
find "$HOME/stash-backups" -name '*.dump' -mtime +14 -delete
trap - EXIT
report ""
