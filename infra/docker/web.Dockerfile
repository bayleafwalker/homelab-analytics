FROM node:24-alpine AS deps

WORKDIR /app

COPY apps/web/frontend/package.json apps/web/frontend/package-lock.json ./
RUN npm ci

FROM node:24-alpine AS builder

WORKDIR /app

COPY --from=deps /app/node_modules ./node_modules
COPY apps/web/frontend ./
# Same reason as infra/docker/Dockerfile: COPY preserves the build context's
# permissions, so normalise them for the non-root uid the cluster runs as.
RUN chmod -R a+rX /app
RUN npm run build

FROM node:24-alpine AS runner

# The app needs node alone. The package managers bring their own old libraries,
# and the base image's system packages can be behind Alpine's fixes.
RUN apk upgrade --no-cache \
  && rm -rf /usr/local/lib/node_modules /opt/yarn-* \
    /usr/local/bin/npm /usr/local/bin/npx /usr/local/bin/corepack \
    /usr/local/bin/yarn /usr/local/bin/yarnpkg

ENV NODE_ENV=production
ENV HOSTNAME=0.0.0.0
ENV PORT=8081
ENV HOMELAB_ANALYTICS_API_BASE_URL=http://api:8080

WORKDIR /app

COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static
COPY --from=builder /app/public ./public
RUN chmod -R a+rX /app

EXPOSE 8081

CMD ["node", "server.js"]
