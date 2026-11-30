#!/bin/sh
# Teste de restauração: restaura cada dump de uma pasta de backup num Postgres temporário e confere
# se o número de tabelas restauradas bate com o do dump.
# Uso: deploy/prod/restore-test.sh [pasta do backup] (padrão: a mais recente em ./backups)
set -eu
dir=${1:-$(ls -d backups/*/ | tail -n 1)}
container=vagacerta-restore-test
docker run -d --name "$container" -e POSTGRES_PASSWORD=restore-test postgres:17-alpine >/dev/null
trap 'docker rm -f "$container" >/dev/null' EXIT
until docker exec "$container" pg_isready -U postgres -h localhost >/dev/null 2>&1; do sleep 1; done
docker cp "$dir/." "$container:/dump"

failed=0
for dump in "$dir"/*.dump; do
  db=$(basename "$dump" .dump)
  docker exec "$container" createdb -U postgres "$db"
  docker exec "$container" pg_restore -U postgres -d "$db" --no-owner --exit-on-error "/dump/$db.dump"
  expected=$(docker exec "$container" pg_restore -l "/dump/$db.dump" | awk '$4 == "TABLE" && $5 != "DATA"' | wc -l)
  restored=$(docker exec "$container" psql -U postgres -d "$db" -tAc \
    "select count(*) from pg_tables where schemaname not in ('pg_catalog', 'information_schema')")
  if [ "$expected" -eq "$restored" ]; then
    echo "OK    $db: $restored tabelas"
  else
    echo "FALHA $db: $restored de $expected tabelas"
    failed=1
  fi
done
exit "$failed"
