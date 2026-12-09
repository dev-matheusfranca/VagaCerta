#!/bin/sh
# Roda uma vez, na primeira subida do Postgres de produção: cria um banco por serviço (DATABASES).
# Sem `set -u`: se o arquivo perder a permissão de execução, o entrypoint do Postgres o carrega com `.`.
for db in $DATABASES; do
  createdb -U "$POSTGRES_USER" "$db" || exit 1
done
