# Plano de ação: do projeto ao produto à venda (web)

## Objetivo

Deixar o VagaCerta pronto para um **piloto fechado com barbearias e salões reais**, já com a assinatura
funcionando em ambiente de testes: o dono cria a conta sozinho, configura o estabelecimento, opera a
agenda do dia a dia pelo painel, o cliente recebe lembrete no WhatsApp e o sistema roda num servidor com
HTTPS, segredos reais, e-mail confiável e backup.

Fica de fora agora o que depende de CNPJ ou do jurídico (nota fiscal, termos, contrato de dados,
cobrança em produção). Está em [melhorias.md](melhorias.md), junto com os itens P2.

**Pronto quando:** cada item abaixo estiver numa branch `feature/*` mesclada em `develop`, com testes,
`npm run build` sem erro e o fluxo verificado no navegador com `docker compose up`.

## Frentes de trabalho

Cada frente é independente, roda numa branch própria e só toca os arquivos da sua área. As frentes
combinam entre si pelos **contratos** da seção seguinte, então podem andar em paralelo.

| Frente | Branch | Serviços e telas |
|---|---|---|
| A. Conta e configuração do estabelecimento | `feature/onboarding` | Keycloak, Catalog, painel de configurações, página por slug |
| B. Agenda do dono | `feature/agenda-dono` | Booking, cards do painel |
| C. Lembretes pelo WhatsApp | `feature/whatsapp` | Notification |
| D. Assinatura | `feature/assinatura` | Novo serviço Billing, tela “Minha assinatura” |
| E. Produção | `feature/producao` | Compose de produção, Traefik, segredos, SMTP, backup, alertas |
| F. Acabamento do site | `feature/acabamento-site` | Home, rodapé, assistente, acessibilidade |

### A. Conta e configuração do estabelecimento (P0)

- [x] Keycloak: cadastro aberto, verificação de e-mail, “Esqueci minha senha”, papel `owner` padrão
      para quem se cadastra, tela de cadastro no tema próprio, SMTP do realm apontando para o mesmo
      servidor de e-mail do Notification.
- [x] Keycloak: cliente de serviço `catalog-service` com permissão para criar grupos e incluir usuários
      (o vínculo dono → estabelecimento continua sendo o grupo com o id do estabelecimento).
- [x] Catalog: `POST /me/business` cria o estabelecimento do usuário logado, cria o grupo e coloca o
      usuário nele. Um usuário só cria um estabelecimento.
- [x] Catalog: o dono edita o próprio estabelecimento (nome, descrição, endereço, telefone, slug, regras
      da agenda) e faz CRUD de serviços, profissionais e expediente semanal.
- [x] Catalog: campo `slug` único e `GET /businesses/by-slug/{slug}`; campo `active` alterado só pelo
      papel `billing`; estabelecimentos inativos não aparecem na listagem pública.
- [x] Web: telas de primeiro acesso (“Crie seu estabelecimento”) e de configurações no painel; rota
      `/:slug` para a página pública do estabelecimento; o painel renova o token depois de criar o
      estabelecimento para receber o grupo novo.

### B. Agenda do dono (P0 e P1)

- [x] Booking: telefone do cliente (`customer_phone`, obrigatório no site, formato brasileiro) no
      agendamento, nos eventos e na lista de espera.
- [x] Booking: bloqueios de agenda (folga, almoço, feriado, férias) por profissional ou para o
      estabelecimento todo; bloqueios somem da disponibilidade e impedem agendamento.
- [x] Booking: agendamento manual pelo dono, que pode ignorar as regras de antecedência mas não o
      conflito.
- [x] Booking: remarcar (mesmo agendamento, novo horário) com evento `booking.rescheduled`.
- [x] Booking: aplicar as regras do estabelecimento: antecedência mínima, janela máxima, prazo para o
      cliente cancelar e intervalo entre atendimentos.
- [x] Booking: recusar agendamento em estabelecimento inativo (`active = false`).
- [x] Booking: `GET /businesses/{id}/customers` com os clientes, total de agendamentos, faltas e último
      atendimento.
- [x] Notification, Analytics, Audit e Webhooks: tratar `booking.rescheduled` (e-mail de remarcação,
      projeções, histórico, novo tipo de webhook).
- [x] Web: no painel, botões “Novo agendamento”, “Bloquear horário” e “Remarcar”, e o card “Clientes”;
      telefone no formulário do cliente.

### C. Lembretes pelo WhatsApp (P1)

- [x] Notification: envio pela API oficial da Meta (WhatsApp Cloud API) com modelos de mensagem de
      utilidade para confirmação, lembrete, cancelamento, remarcação e vaga da lista de espera.
- [x] Desligado quando `WHATSAPP_TOKEN` não está configurado; o e-mail continua sempre.
- [x] Mesmas garantias do e-mail: fila no RabbitMQ, novas tentativas, dead-letter, idempotência.

### D. Assinatura (P0, em ambiente de testes)

- [x] Novo serviço `billing` com banco próprio: planos (Solo e Equipe), teste grátis de 14 dias que
      começa quando o estabelecimento é criado, estado da assinatura.
- [x] Integração com o Asaas em **sandbox**: cliente, assinatura recorrente (Pix, boleto e cartão) e
      link de pagamento; webhook do Asaas atualiza o estado.
- [x] Ao vencer o teste ou ficar inadimplente além da tolerância, o Billing marca o estabelecimento como
      inativo no Catalog; ao pagar, reativa.
- [x] Web: “Minha assinatura” no painel (plano, situação, próxima cobrança, pagar, trocar de plano,
      cancelar) e aviso de teste acabando.
- [x] Gateway, Compose, Helm e CI incluem o serviço novo.

### E. Produção (P0 e P1)

- [x] `docker-compose.prod.yml`: HTTPS automático no Traefik (Let's Encrypt), só a porta 443/80 aberta,
      ferramentas de desenvolvimento (Mailpit, Kafka UI, dashboard do Traefik, Swagger) fora.
- [x] Segredos por variáveis de ambiente (`.env.example` documentado): senhas dos bancos, do Keycloak,
      dos clientes de serviço; realm com `sslRequired: external` e URLs do domínio.
- [x] SMTP real com usuário, senha e TLS (Notification e Keycloak); guia de SPF, DKIM e DMARC.
- [x] Backup diário de todos os bancos com retenção, script de restauração e teste de restauração.
- [x] Alertas no Grafana: fila de e-mail parada, dead-letter crescendo, serviço fora do ar, disco.
- [x] Guia de deploy numa VPS de 8 GB.

### F. Acabamento do site (P0 e P1)

- [x] Home voltada ao dono do negócio: proposta, como funciona, preços e “Criar conta grátis”; a
      vitrine de estabelecimentos sai da home.
- [x] Menu “Assistente” só aparece quando o assistente está no ar; o chat mostra erro claro se cair.
- [x] Rodapé de produto; plural de “agendamento”; nome acessível nos botões de data e horário.

## Contratos entre as frentes

**Catalog: `BusinessDetail`** ganha (frente A), com estes nomes e padrões:

| Campo | Tipo | Padrão |
|---|---|---|
| `slug` | texto, `^[a-z0-9-]{3,60}$`, único | gerado do nome |
| `phone` | texto, até 20 | `""` |
| `active` | booleano | `true` |
| `min_advance_minutes` | inteiro ≥ 0 | `60` |
| `max_advance_days` | inteiro 1 a 365 | `60` |
| `cancel_deadline_hours` | inteiro ≥ 0 | `2` |
| `buffer_minutes` | inteiro 0 a 120 | `0` |

O cliente do Catalog no Booking (frente B) lê esses campos com os mesmos padrões, para funcionar antes e
depois da mesclagem.

**Catalog: ativação** (frente A cria, frente D usa): `PUT /businesses/{id}/active` com corpo
`{"active": bool}`, exige o papel `billing`. O Keycloak ganha o papel `billing` e o cliente de serviço
`billing-service` com esse papel.

**Início do teste grátis** (frente D): o Catalog não avisa o Billing. O Billing cria a assinatura em
teste na primeira consulta do dono a `GET /businesses/{id}/subscription`, que o painel faz ao abrir, e
conta os 14 dias a partir dela.

**Eventos de agendamento** (frente B publica, frente C consome): `booking.created`, `booking.cancelled`
e o novo `booking.rescheduled` levam `customer_phone` (texto E.164, `+55…`, ou `null` em agendamentos
antigos). `booking.rescheduled` leva os mesmos campos de `booking.created` mais `previous_starts_at`.
Os eventos de oferta da lista de espera levam `customer_phone` da entrada.

**Papéis:** `owner` (dono), `admin` (plataforma), `booking-holds` (Waitlist), `billing` (Billing).

## Regras para quem executa

- Branch a partir de `develop`, Conventional Commits em português, sem coautoria nas mensagens.
- Código mínimo, no estilo do projeto (skill `minimal-code`). Migração Alembic para toda mudança de banco.
- Toda regra nova com teste. Contratos Pact atualizados quando a API ou o evento mudar.
- Não editar `README.md` e `CHANGELOG.md`: são atualizados na integração.
- Testes rodam em container (o Python local é bloqueado pelo Windows); ver a receita no fim.

### Receita de testes

```bash
MSYS_NO_PATHCONV=1 docker run --rm -v "$(cygpath -w $PWD)":/app -w /app \
  -v vc-venv-<frente>:/venv -v vc-uvcache:/root/.cache/uv \
  -v //var/run/docker.sock:/var/run/docker.sock \
  -e UV_PROJECT_ENVIRONMENT=/venv -e UV_LINK_MODE=copy \
  -e TESTCONTAINERS_HOST_OVERRIDE=host.docker.internal \
  ghcr.io/astral-sh/uv:python3.13-bookworm \
  sh -c "uv sync --locked -q && uv run pytest -q services/<serviço>"
```

Front-end: `npm --prefix web run build`.

## Situação em 30/11/2026

Todas as frentes foram mescladas em `develop`. A suíte passa (191 testes, mypy, ruff, lint-imports e
build do front), e o fluxo do dono foi verificado no navegador: cadastro, confirmação de e-mail, criação
do estabelecimento, configurações, agendamento pelo link próprio com telefone, bloqueio, encaixe,
remarcação, clientes, teste grátis e desativação pelo Billing.

Ainda por verificar, porque dependem de contas externas ou de um servidor de staging:

- [ ] Checkout e webhook no sandbox do Asaas (precisa da chave de sandbox e de um túnel ou domínio).
- [ ] Envio pelo WhatsApp com os modelos aprovados no Meta Business.
- [ ] Primeiro `up` com `docker-compose.prod.yml`: `keycloak-config.sh`, Keycloak em modo `start` com
      Postgres, certificado do Let's Encrypt e validação dos alertas pelo Grafana.
- [ ] Contrato Pact Booking → Catalog com os campos das regras da agenda.

## Próxima fase: do piloto à venda (09/12/2026)

Ordem combinada. Os itens que dependem de CNPJ, jurídico e contas externas estão em
[melhorias.md](melhorias.md) e andam em paralelo.

1. [ ] Ambiente de desenvolvimento: Docker Desktop e language servers (Pyright, TypeScript e Vue).
2. [ ] **Produção mais leve** (`feature/enxugar-producao`), sem mudar a arquitetura:
   - [x] Um Postgres só, com um banco por serviço; os nomes `<banco>-db` viram apelidos dele.
   - [x] Telemetria no Grafana Cloud com um coletor leve na VPS (perfil `telemetry-cloud`), e o Grafana
         LGTM local como alternativa (perfil `telemetry-local`).
   - [x] Kafka com 256 MB de heap e limite de 512 MB.
   - [x] Assistente e servidor MCP fora da produção.
   - [ ] Medir com `docker stats` no staging e decidir o tamanho da VPS.
3. [ ] Staging numa VPS: domínio, HTTPS, SMTP com SPF/DKIM/DMARC, backup, alertas no Grafana Cloud e o
       teste de carga (`load/booking.js`) contra ele.
4. [ ] Asaas sandbox de ponta a ponta e o contrato Pact Booking → Catalog com as regras da agenda.
5. [x] LGPD mínima: termos e política de privacidade (`/termos` e `/privacidade`, com a razão social e o
       CNPJ a preencher em `web/src/config.ts`), aceite no cadastro do dono (Keycloak) e no agendamento e
       na lista de espera, exclusão dos dados de um cliente pelo painel, auditoria sem dados pessoais e
       cópias técnicas apagadas depois de 30 dias. Falta revisão de um advogado.
6. [x] Kit de divulgação no painel (link, QR code, cartaz, textos para Instagram e WhatsApp), checklist de
       primeiros passos e botão de ajuda (`SUPPORT_WHATSAPP`).
7. [x] Funil do produto (`deploy/prod/funil.sh`). A importação de clientes fica para depois do piloto: sem
       uma ação que use a lista importada (convite, campanha), ela só ocuparia espaço.
8. [ ] Piloto com 5 a 10 barbearias, medindo faltas e uso semanal.
9. [ ] Depois do piloto: sinal por Pix, cobrança em produção e divulgação paga.

Mais tarde, se o custo da VPS pesar: workers dentro do processo da própria API e, depois, um monólito
modular com as mesmas fronteiras entre módulos.
