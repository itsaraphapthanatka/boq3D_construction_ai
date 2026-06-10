# syntax=docker/dockerfile:1

# ---- Build stage: compile the SPA to static assets ----
FROM node:22-alpine AS build
WORKDIR /app

# Install against the lockfile for reproducible builds (cached unless deps change).
COPY package.json package-lock.json ./
RUN npm ci

# VITE_API_BASE_URL is intentionally left UNSET: the bundle then calls the API
# same-origin at /api/v1, which Nginx (runtime stage) reverse-proxies to the api
# service. No CORS, one origin. .dockerignore keeps any local .env out of the build.
COPY . .
RUN npm run build

# ---- Runtime stage: serve static assets + reverse-proxy /api ----
FROM nginx:1.27-alpine AS runtime

# Replace the stock server block with our SPA + API-proxy config.
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80

# Liveness: the SPA index always returns 200 once Nginx is up. Probe 127.0.0.1, NOT localhost:
# Alpine resolves localhost to ::1 first, but nginx `listen 80;` binds IPv4 only -> refused.
HEALTHCHECK --interval=10s --timeout=5s --start-period=5s --retries=5 \
    CMD wget -qO /dev/null http://127.0.0.1/ || exit 1

# Base image's CMD already runs `nginx -g 'daemon off;'`.
