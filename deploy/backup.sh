#!/bin/sh
# Copies both databases safely while they run, keeping the last 14 days of each.
# The product's and the waitlist's are separate files with separate lifecycles.
# Run daily from cron on the server (GO_LIVE.md step 3):
#   17 3 * * * /home/ubuntu/stash/deploy/backup.sh >> /home/ubuntu/stash-backup.log 2>&1
set -eu
cd "$(dirname "$0")"
mkdir -p "$HOME/stash-backups"
stamp=$(date -u +%Y-%m-%d)

backup() {  # service, database file inside its container, backup name
  docker compose exec -T "$1" python -c "
import sqlite3
src = sqlite3.connect('$2'); dst = sqlite3.connect('/data/backup.db')
src.backup(dst); dst.close(); src.close()"
  docker compose cp "$1:/data/backup.db" "$HOME/stash-backups/$3-$stamp.db"
  echo "$(date -u) backed up $1 to $3-$stamp.db"
}

backup stash /data/stash.db stash
backup waitlist /data/waitlist.db waitlist
find "$HOME/stash-backups" -name '*.db' -mtime +14 -delete
