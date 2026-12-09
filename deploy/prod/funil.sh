#!/bin/sh
# Funil do piloto, direto dos bancos de produção: contas criadas, estabelecimentos, quem já recebeu
# agendamentos e a situação das assinaturas. Uso: deploy/prod/funil.sh
set -eu
q() { docker compose exec -T postgres psql -U vagacerta -d "$1" -tAc "$2"; }

echo "Contas criadas no Keycloak:        $(q keycloak "select count(*) from user_entity u join realm r on r.id = u.realm_id where r.name = 'vagacerta' and u.service_account_client_link is null")"
echo "Estabelecimentos criados:          $(q catalog "select count(*) from businesses where owner_id is not null")"
echo "  com serviço e profissional:      $(q catalog "select count(*) from businesses b where owner_id is not null and exists (select 1 from services s where s.business_id = b.id) and exists (select 1 from professionals p where p.business_id = b.id)")"
echo "Com pelo menos 1 agendamento:      $(q booking "select count(distinct business_id) from bookings")"
echo "Com agendamento nos últimos 7 dias: $(q booking "select count(distinct business_id) from bookings where starts_at > now() - interval '7 days'")"
echo "Assinaturas por situação:"
q billing "select '  ' || status || ': ' || count(*) from subscriptions group by status order by status"
