#!/bin/bash
# Ajusta o realm vagacerta, importado do JSON de desenvolvimento, para produção. Roda a cada
# `docker compose up` (serviço keycloak-config) e pode rodar de novo sem efeito colateral.
set -euo pipefail

kcadm=/opt/keycloak/bin/kcadm.sh
realm=(-r vagacerta)

client_id() {
  $kcadm get clients "${realm[@]}" -q "clientId=$1" --fields id --format csv --noquotes
}

$kcadm config credentials --server http://keycloak:8080/auth --realm master \
  --user "$KEYCLOAK_ADMIN" --password "$KEYCLOAK_ADMIN_PASSWORD"

if [ "$SMTP_PORT" = 465 ]; then ssl=true starttls=false; else ssl=false starttls=true; fi
$kcadm update realms/vagacerta \
  -s sslRequired=external \
  -s "smtpServer.host=$SMTP_HOST" \
  -s "smtpServer.port=$SMTP_PORT" \
  -s "smtpServer.from=$MAIL_FROM" \
  -s smtpServer.fromDisplayName=VagaCerta \
  -s smtpServer.auth=true \
  -s "smtpServer.user=$SMTP_USERNAME" \
  -s "smtpServer.password=$SMTP_PASSWORD" \
  -s "smtpServer.ssl=$ssl" \
  -s "smtpServer.starttls=$starttls"

# Aceite dos termos de uso e da política de privacidade no primeiro acesso de quem se cadastra.
$kcadm update authentication/required-actions/TERMS_AND_CONDITIONS "${realm[@]}" \
  -s enabled=true -s defaultAction=true

$kcadm update "clients/$(client_id vagacerta-web)" "${realm[@]}" \
  -s "rootUrl=https://$DOMAIN" \
  -s "redirectUris=[\"https://$DOMAIN/*\"]" \
  -s "attributes.\"post.logout.redirect.uris\"=https://$DOMAIN/*"

# catalog-service e billing-service chegam com as frentes A e D; enquanto não existirem, são pulados.
for client in waitlist-service:WAITLIST_CLIENT_SECRET catalog-service:CATALOG_CLIENT_SECRET \
  billing-service:BILLING_CLIENT_SECRET; do
  id=$(client_id "${client%%:*}")
  secret_var=${client#*:}
  if [ -n "$id" ]; then
    $kcadm update "clients/$id" "${realm[@]}" -s "secret=${!secret_var}"
  fi
done

# Os usuários de demonstração têm senha pública. Saem só na primeira vez, para não apagar um usuário
# criado depois com o mesmo nome.
if [[ $($kcadm get realms/vagacerta --fields attributes) != *demoUsersRemoved* ]]; then
  for username in barbearia clinica admin; do
    id=$($kcadm get users "${realm[@]}" -q "username=$username" -q exact=true --fields id --format csv --noquotes)
    if [ -n "$id" ]; then
      $kcadm delete "users/$id" "${realm[@]}"
    fi
  done
  $kcadm update realms/vagacerta -s attributes.demoUsersRemoved=true
fi

echo "Realm vagacerta configurado para https://$DOMAIN"
