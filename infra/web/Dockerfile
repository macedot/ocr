# Standalone frontend (optional). Use this if you want the SPA on its own
# hostname and reverse-proxy /api + /assets back to the FastAPI service.
# The default compose stack does NOT use this image — the api image already
# serves the built SPA from /.
#
# This file is here for users who want to split the web tier out (e.g. put
# Cloudflare / a CDN in front).
ARG NODE_IMAGE=node:22-alpine
ARG NGINX_IMAGE=nginx:1.27-alpine

FROM ${NODE_IMAGE} AS web-build
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm ci || npm install
COPY frontend/ ./
RUN npm run build

FROM ${NGINX_IMAGE}
COPY --from=web-build /web/dist /usr/share/nginx/html
COPY infra/web/nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
