FROM node:22-bookworm-slim AS build
WORKDIR /web
COPY package*.json ./
RUN npm ci --no-audit --no-fund
COPY src ./src
COPY public ./public
COPY workspace ./workspace
COPY vite.config.js index.html site.mjs ./
ARG VITE_SITE_ORIGIN
ENV VITE_SITE_ORIGIN=$VITE_SITE_ORIGIN
ARG VITE_API_ORIGIN
ENV VITE_API_ORIGIN=${VITE_API_ORIGIN}
RUN test -n "$VITE_API_ORIGIN" && npm run build

FROM nginxinc/nginx-unprivileged:alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /web/dist /usr/share/nginx/html
EXPOSE 8080
