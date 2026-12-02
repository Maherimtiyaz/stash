#!/bin/sh
# Runs once, when the Postgres volume is first created. Makes two databases with
# their own login roles, so each service can reach only its own data:
#   stash           owned by role "stash"     (the product)
#   stash_waitlist  owned by role "waitlist"  (the waitlist service)
set -eu
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres \
  -v stash_pw="$STASH_DB_PASSWORD" -v waitlist_pw="$WAITLIST_DB_PASSWORD" <<'SQL'
CREATE ROLE stash LOGIN PASSWORD :'stash_pw';
CREATE ROLE waitlist LOGIN PASSWORD :'waitlist_pw';
CREATE DATABASE stash OWNER stash;
CREATE DATABASE stash_waitlist OWNER waitlist;
REVOKE ALL ON DATABASE stash FROM PUBLIC;
REVOKE ALL ON DATABASE stash_waitlist FROM PUBLIC;
SQL
