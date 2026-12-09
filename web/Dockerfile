FROM node:24-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# WhatsApp do suporte no painel (só dígitos, com o 55); sem ele, o botão abre um e-mail.
ARG VITE_SUPPORT_WHATSAPP=
RUN npm run build

# Variante oficial do nginx que roda sem root, na porta 8080.
FROM nginxinc/nginx-unprivileged:1.31-alpine
USER root
RUN apk upgrade --no-cache
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
USER 101
