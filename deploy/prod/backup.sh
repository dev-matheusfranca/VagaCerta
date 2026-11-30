#!/bin/sh
# pg_dump de cada banco em DATABASES (host <banco>-db) para /backups/<data>/, no formato custom (já
# compactado), e apaga as pastas com mais de BACKUP_RETENTION_DAYS dias.
set -eu
dir=/backups/$(date -u +%Y-%m-%dT%H%M)
mkdir -p "$dir"
for db in $DATABASES; do
  pg_dump -h "$db-db" -Fc -f "$dir/$db.dump" "$db"
done
echo "Backup concluído em $dir"
find /backups -mindepth 1 -maxdepth 1 -type d -mtime +"$BACKUP_RETENTION_DAYS" -exec rm -rf {} +
