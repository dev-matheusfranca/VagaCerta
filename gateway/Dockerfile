FROM traefik:v3.7
COPY dynamic.yml /etc/traefik/dynamic.yml
# Pasta do certificado do Let's Encrypt em produção: o volume herda o dono.
RUN mkdir /letsencrypt && chown 65532 /letsencrypt
USER 65532
