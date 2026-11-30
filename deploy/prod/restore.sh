#!/bin/sh
# Restaura um banco a partir do backup: deploy/prod/restore.sh <banco> [pasta, ex. 2026-12-01T0300]
# Sem a pasta, usa o backup mais recente. Pare antes os serviços que usam o banco.
set -eu
db=$1
dir=${2:-}
docker compose exec -T -e DB="$db" -e DIR="$dir" backup sh -c '
  set -eu
  dir=${DIR:-$(ls /backups | tail -n 1)}
  echo "Restaurando $DB de /backups/$dir"
  pg_restore -h "$DB-db" -d "$DB" --clean --if-exists --no-owner --single-transaction "/backups/$dir/$DB.dump"
'
