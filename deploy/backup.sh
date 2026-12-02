#!/bin/sh
# Dumps both databases (the product's and the waitlist's, which have separate lifecycles)
# while they run, keeping the last 14 days of each.
# Run daily from cron on the server (GO_LIVE.md step 3):
#   17 3 * * * /home/ubuntu/stash/deploy/backup.sh >> /home/ubuntu/stash-backup.log 2>&1
# Restore one with:
#   docker compose exec -T postgres pg_restore -U postgres --clean --if-exists -d stash < stash-YYYY-MM-DD.dump
set -eu
cd "$(dirname "$0")"
mkdir -p "$HOME/stash-backups"
stamp=$(date -u +%Y-%m-%d)

for db in stash stash_waitlist; do
  out="$HOME/stash-backups/$db-$stamp.dump"
  docker compose exec -T postgres pg_dump -U postgres --format=custom "$db" > "$out.part"
  mv "$out.part" "$out"
  echo "$(date -u) backed up $db to $(basename "$out")"
done
find "$HOME/stash-backups" -name '*.dump' -mtime +14 -delete
