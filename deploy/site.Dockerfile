# The built site, served by Caddy, which is also the only door to the API.
FROM node:24-bookworm-slim@sha256:57701ab7c5e907b8a28c043c4ae5dad66156fc2016bc05602f07d688cf2c0202 AS build
WORKDIR /site
COPY frontend/package.json frontend/package-lock.json frontend/.npmrc ./
RUN npm ci
COPY frontend ./
COPY deploy/write-policy.mjs ./
# Shared links show a picture, and its address has to be complete.
ARG SITE_ADDRESS
RUN npm run build && npm run check:build \
  && node write-policy.mjs > /policy.caddy \
  && rm -r dist/.vite

FROM caddy:2-alpine@sha256:003a97808e781aa9f7e75cc2f43d34d461099031faf5e20faefb9f61126836f0
# Caddy listens on 8080 and 8443 here, so it needs no special right to open low ports.
# /state keeps the HTTPS certificates.
RUN setcap -r /usr/bin/caddy && install -d -o 10001 -g 10001 /state
ENV XDG_DATA_HOME=/state XDG_CONFIG_HOME=/tmp
COPY deploy/Caddyfile /etc/caddy/Caddyfile
COPY --from=build /policy.caddy /etc/caddy/policy.caddy
COPY --from=build /site/dist /srv
RUN SITE_ADDRESS=http://localhost caddy validate --config /etc/caddy/Caddyfile
USER 10001:10001
