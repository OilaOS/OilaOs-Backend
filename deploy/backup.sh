#!/bin/sh
# Daily database dump, 14 days kept. Installed in cron; restore with `pg_restore -c -d oilaos`.
set -eu
DIR=/var/backups/oilaos
umask 077
mkdir -p "$DIR"
cd "$(dirname "$0")"
docker compose exec -T db pg_dump -U oilaos -Fc oilaos > "$DIR/oilaos-$(date +%F).dump.tmp"
mv "$DIR/oilaos-$(date +%F).dump.tmp" "$DIR/oilaos-$(date +%F).dump"
find "$DIR" -name 'oilaos-*.dump' -mtime +14 -delete
