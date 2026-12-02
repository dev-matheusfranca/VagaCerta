#!/usr/bin/env bash
# Volta a demonstração ao estado inicial: apaga os dados e sobe tudo de novo com os dados de exemplo,
# com as datas relativas a hoje. Perfis extras passam direto: deploy/demo/reset.sh --profile ai
set -euo pipefail
cd "$(dirname "$0")/../.."

# Os bancos ficam em volumes anônimos, que saem com os containers; o modelo do Ollama (volume
# nomeado) fica, para não baixar de novo.
docker compose "$@" rm --stop --force --volumes
# Os celulares do histórico são fictícios: o WhatsApp fica desligado enquanto o seed é processado.
WHATSAPP_TOKEN= docker compose "$@" up --build --detach --wait
echo "Pronto: http://localhost:8080/painel (barbearia / vagacerta)"
