# Deploy em produção

Passo a passo para rodar o VagaCerta numa VPS Ubuntu (24.04 LTS) com 8 GB de RAM, 4 vCPU e pelo menos
80 GB de disco, com domínio próprio e HTTPS.

O ambiente de produção é o `docker-compose.yml` com o override `docker-compose.prod.yml`, que:

- coloca o Traefik nas portas 80 e 443 com certificado automático do Let's Encrypt (a 80 só redireciona
  para HTTPS e responde o desafio HTTP-01);
- não publica nenhuma outra porta: bancos, Kafka, RabbitMQ e APIs só na rede interna, e o Grafana (no
  perfil `telemetry-local`) só em `127.0.0.1:3000`;
- deixa de fora Mailpit, Kafka UI, o dashboard do Traefik, o Swagger das APIs, os dados de demonstração e
  o assistente (o servidor MCP só sobe com `--profile ai`);
- junta os bancos num Postgres só, com um banco por serviço;
- lê todas as senhas e segredos do `.env`, guarda os dados em volumes e limita a memória de cada
  container;
- sobe o Keycloak em modo de produção, com banco próprio no mesmo Postgres;
- faz backup diário de todos os bancos e manda a telemetria para o Grafana Cloud ou para um Grafana na
  própria VPS (seção 9).

## 1. DNS

No provedor do domínio, crie um registro `A` (e `AAAA`, se a VPS tiver IPv6) apontando o domínio do site,
por exemplo `agenda.exemplo.com.br`, para o IP da VPS. Espere propagar (`dig +short agenda.exemplo.com.br`)
antes de subir: o Let's Encrypt valida pelo DNS na primeira requisição.

## 2. Servidor

```bash
# Usuário sem root para operar
adduser deploy && usermod -aG sudo deploy

# Firewall: só SSH, HTTP e HTTPS
sudo ufw allow OpenSSH && sudo ufw allow 80/tcp && sudo ufw allow 443/tcp && sudo ufw enable

# 2 GB de swap, para picos de memória não derrubarem containers
sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab

# Docker Engine e plugin Compose pelo repositório oficial (https://docs.docker.com/engine/install/ubuntu/)
sudo apt-get update && sudo apt-get install -y ca-certificates curl git
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | sudo tee /etc/apt/sources.list.d/docker.list
sudo apt-get update && sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
sudo usermod -aG docker deploy
```

O Compose precisa ser 2.24 ou mais novo (o override usa `!reset` e `!override`): `docker compose version`.

O Docker publica portas por fora do `ufw`, mas o override só publica 80 e 443 (e o Grafana em
`127.0.0.1`), então o firewall continua valendo para o resto.

## 3. Configuração

```bash
git clone https://github.com/<conta>/VagaCerta.git && cd VagaCerta
git checkout v<versão>
cp .env.example .env && chmod 600 .env
```

Preencha o `.env`. Cada variável está explicada nele. Gere senhas e segredos com `openssl rand -hex 24`
(só letras e números, porque várias entram em URLs de conexão). O `.env` fica fora do Git.

| Variável | Para quê |
|---|---|
| `COMPOSE_FILE` | Faz `docker compose` já usar o override de produção |
| `DOMAIN`, `ACME_EMAIL` | Domínio do site e e-mail do Let's Encrypt |
| `POSTGRES_PASSWORD` | Senha do usuário `vagacerta` em todos os bancos |
| `KEYCLOAK_ADMIN`, `KEYCLOAK_ADMIN_PASSWORD` | Administrador inicial do Keycloak |
| `WAITLIST_CLIENT_SECRET`, `CATALOG_CLIENT_SECRET`, `BILLING_CLIENT_SECRET` | Segredos dos clientes de serviço do Keycloak |
| `RABBITMQ_USER`, `RABBITMQ_PASSWORD` | Usuário do RabbitMQ |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `MAIL_FROM` | Envio de e-mail (Notification, Keycloak e Grafana) |
| `COMPOSE_PROFILES` | `telemetry-cloud` (Grafana Cloud) ou `telemetry-local` (Grafana na VPS) |
| `GRAFANA_CLOUD_OTLP_ENDPOINT`, `GRAFANA_CLOUD_OTLP_AUTH` | Envio da telemetria ao Grafana Cloud |
| `GRAFANA_ADMIN_PASSWORD`, `ALERT_EMAIL` | Login do Grafana local e destino dos alertas |
| `BACKUP_DIR`, `BACKUP_RETENTION_DAYS` | Pasta dos backups e por quantos dias mantê-los |
| `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID` | Opcionais: lembretes pelo WhatsApp |
| `SUPPORT_WHATSAPP` | Opcional: WhatsApp do suporte no botão "Ajuda" do painel |

## 4. Subir

```bash
docker compose up -d --build
docker compose ps
```

A primeira subida leva alguns minutos: o Keycloak compila a configuração de produção, cria o banco e
importa o realm. Depois dele, o serviço `keycloak-config` (`deploy/prod/keycloak-config.sh`) ajusta o realm
para produção e termina: `sslRequired: external`, URLs de login e logout com o domínio, segredos dos
clientes de serviço vindos do `.env`, SMTP do realm, e remoção dos usuários de demonstração (que têm senha
pública). Ele roda a cada `up` e pode rodar de novo sem problema.

Confira:

```bash
docker compose logs keycloak-config      # "Realm vagacerta configurado para https://..."
docker compose logs gateway | grep -i acme   # erros do certificado, se houver
curl -I https://agenda.exemplo.com.br    # 200, com certificado válido
```

O realm só é importado do `keycloak/vagacerta-realm.json` quando ainda não existe. Mudanças posteriores no
JSON não chegam a um Keycloak já em produção: aplique pelo console de administração ou acrescente ao
`keycloak-config.sh`.

## 5. Primeiro acesso ao Keycloak

1. Entre em `https://DOMAIN/auth/admin` com `KEYCLOAK_ADMIN` e `KEYCLOAK_ADMIN_PASSWORD`.
2. No realm `master`, crie um usuário administrador permanente com senha forte e o papel `admin`, entre
   com ele e apague o administrador temporário de bootstrap. Ative OTP (Authentication > Required actions)
   para ele.
3. No realm `vagacerta`, crie o usuário da plataforma com o papel `admin`, se for usar o painel de
   administração do catálogo.
4. Em Realm settings > Email, use “Test connection” para conferir o SMTP.

## 6. E-mail: SMTP, SPF, DKIM e DMARC

Use um provedor de envio transacional (Amazon SES, Brevo, Postmark, Resend, Mailgun etc.) e um endereço
do próprio domínio em `MAIL_FROM`. Porta 587 usa STARTTLS; 465 usa TLS direto. O mesmo SMTP serve ao
Notification, ao Keycloak (verificação de e-mail e senha esquecida) e aos alertas do Grafana.

Sem os três registros abaixo, os e-mails caem no spam ou são recusados (Gmail e Yahoo exigem desde 2024):

- **SPF** (TXT no domínio do `MAIL_FROM`): autoriza os servidores do provedor a enviar pelo domínio. Ex.:
  `v=spf1 include:<valor que o provedor indicar> ~all`. Só pode haver um registro SPF por domínio; junte os
  `include` se já existir um.
- **DKIM** (CNAME ou TXT que o provedor gera, ex. `<seletor>._domainkey.exemplo.com.br`): assina cada
  mensagem. Ative no painel do provedor e espere ele validar.
- **DMARC** (TXT em `_dmarc.exemplo.com.br`): diz o que fazer com mensagens que falham SPF/DKIM e para
  onde mandar relatórios. Comece só monitorando e endureça depois de algumas semanas sem falhas:
  `v=DMARC1; p=none; rua=mailto:dmarc@exemplo.com.br` → `p=quarantine` → `p=reject`.

Teste mandando um e-mail para [mail-tester.com](https://www.mail-tester.com) ou para uma conta Gmail
(“Mostrar original” mostra `SPF: PASS`, `DKIM: PASS`, `DMARC: PASS`).

## 7. Backup e restauração

O serviço `backup` faz `pg_dump` (formato custom, já compactado) de cada banco do Postgres, inclusive o
do Keycloak, todo dia às 03:00 UTC, em `BACKUP_DIR/<data>/<banco>.dump`, e apaga as pastas com mais de
`BACKUP_RETENTION_DAYS` dias.

```bash
docker compose exec backup /backup.sh       # backup na hora (faça antes de toda atualização)
ls backups/

# Restaurar um banco (o backup mais recente, ou uma pasta específica)
docker compose stop catalog
deploy/prod/restore.sh catalog
deploy/prod/restore.sh catalog 2026-12-01T0300
docker compose start catalog

# Teste de restauração: restaura cada dump num Postgres temporário e confere as tabelas
deploy/prod/restore-test.sh
```

Rode o `restore-test.sh` todo mês (ou num cron do servidor). Um backup só na própria VPS some junto com
ela: copie a pasta para fora, por exemplo para um bucket S3 compatível com o
[rclone](https://rclone.org) num cron do servidor:

```bash
# crontab -e (depois de `rclone config` com o bucket)
30 3 * * * rclone copy /home/deploy/VagaCerta/backups remoto:vagacerta-backups --max-age 48h
```

Os demais volumes (RabbitMQ, Kafka, Grafana, certificado) não precisam de backup: são filas transitórias,
telemetria e um certificado que o Traefik pede de novo.

## 8. Atualizar de versão

```bash
docker compose exec backup /backup.sh
git fetch --tags && git checkout v<nova versão>
diff .env.example <(git show v<versão anterior>:.env.example)   # variáveis novas?
docker compose up -d --build
docker compose ps
```

As migrações de banco rodam sozinhas na subida de cada serviço. Para voltar, faça checkout da versão
anterior, restaure os bancos do backup e suba de novo.

## 9. Alertas e observabilidade

`COMPOSE_PROFILES` escolhe onde fica a telemetria. Nos dois casos o destino atende pelo nome `lgtm` na rede
interna, então os serviços e o Traefik não mudam.

### Grafana Cloud (`telemetry-cloud`, padrão)

Na VPS fica só um OpenTelemetry Collector (até 128 MB, `observability/otelcol-cloud.yaml`), que recebe
traces, métricas e logs, mede o disco e as filas do RabbitMQ e manda tudo para o Grafana Cloud (o plano
gratuito basta para o piloto).

1. Crie a conta e a stack em [grafana.com](https://grafana.com). Em *Connections > OpenTelemetry (OTLP)*,
   gere um token e copie o endpoint (`https://otlp-gateway-prod-<região>.grafana.net/otlp`) e o ID da
   instância.
2. No `.env`: `GRAFANA_CLOUD_OTLP_ENDPOINT` com o endpoint e `GRAFANA_CLOUD_OTLP_AUTH` com
   `echo -n '<ID da instância>:<token>' | base64 -w0`.
3. `docker compose logs otelcol` não deve mostrar erros de exportação; em *Explore*, os serviços aparecem
   pelo `service_name`.
4. Recrie os alertas da tabela abaixo em *Alerting > Alert rules*, com as mesmas consultas de
   `observability/alerting.yaml` (lá elas apontam para o Prometheus local; no Cloud, escolha a fonte
   `grafanacloud-<stack>-prom`), e um *contact point* de e-mail para `ALERT_EMAIL`. Sem isso, nenhum
   alerta é enviado.

### Grafana na VPS (`telemetry-local`)

O Grafana LGTM (Grafana, Prometheus, Loki e Tempo, até 1,5 GB) roda na própria VPS com os alertas já
provisionados. Só escuta em `127.0.0.1:3000`. Acesse por túnel SSH:

```bash
ssh -L 3000:localhost:3000 deploy@<ip da VPS>
# abra http://localhost:3000 e entre com admin / GRAFANA_ADMIN_PASSWORD
```

Os alertas (`observability/alerting.yaml`) mandam e-mail para `ALERT_EMAIL`:

| Alerta | Quando |
|---|---|
| Serviço sem enviar métricas | Um serviço que mandava métricas na última hora parou (fora do ar ou travado) |
| Fila de e-mail parada | A fila `notification.email` tem mensagens há 15 minutos |
| Dead-letter de e-mail crescendo | Entrou e-mail em `notification.email.dead` nos últimos 30 minutos |
| Erros 5xx no gateway | Um serviço respondeu mais de 5 erros 5xx em 5 minutos pelo Traefik |
| Disco quase cheio | O disco do Docker passou de 85% |

As métricas de disco e das filas do RabbitMQ vêm de `observability/otelcol-prod.yaml`, somado ao coletor
da imagem; as do Traefik, por OTLP. Para testar o envio, em Alerting > Contact points > VagaCerta use
“Test”.

## Funil do piloto

`deploy/prod/funil.sh` conta, direto dos bancos, quantas contas foram criadas, quantas viraram
estabelecimento configurado, quantas já recebem agendamentos (e na última semana) e a situação das
assinaturas. Rode toda semana durante o piloto para ver onde os donos param.

## Memória

Com `telemetry-cloud`, os limites do override somam perto de 7 GB (6,4 GB depois que o `keycloak-config`
termina): um Postgres (até 512 MB), Keycloak (até 1 GB), Kafka e RabbitMQ (até 512 MB cada), o coletor
(até 128 MB) e os 14 processos Python (até 256 MB cada). Com `telemetry-local`, some 1,5 GB do Grafana
LGTM. O uso típico fica bem abaixo dos limites: 8 GB sobram, e 4 GB com os 2 GB de swap devem bastar para
o piloto, mas confirme. Acompanhe com `docker stats` nas primeiras semanas e ajuste `mem_limit` no
override se algum container for reiniciado por falta de memória (`docker compose ps` mostra os reinícios).
