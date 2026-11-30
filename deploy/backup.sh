#!/bin/sh
# Copies Stash's database safely while it runs, keeping the last 14 days.
# Run daily from cron on the server (GO_LIVE.md step 3):
#   17 3 * * * /home/ubuntu/stash/deploy/backup.sh >> /home/ubuntu/stash-backup.log 2>&1
set -eu
cd "$(dirname "$0")"
mkdir -p "$HOME/stash-backups"
stamp=$(date -u +%Y-%m-%d)
docker compose exec -T stash python -c "
import sqlite3
src = sqlite3.connect('/data/stash.db'); dst = sqlite3.connect('/data/backup.db')
src.backup(dst); dst.close(); src.close()"
docker compose cp stash:/data/backup.db "$HOME/stash-backups/stash-$stamp.db"
find "$HOME/stash-backups" -name 'stash-*.db' -mtime +14 -delete
echo "$(date -u) backed up to stash-$stamp.db"
