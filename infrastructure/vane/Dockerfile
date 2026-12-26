FROM node:24.5.0-slim AS builder

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates python3 make g++ sqlite3 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /home/vane
COPY upstream/package.json upstream/yarn.lock ./

RUN corepack enable \
    && corepack prepare yarn@1.22.22 --activate \
    && yarn install --frozen-lockfile --network-timeout 600000

COPY upstream/ ./
COPY evidence-route.ts ./src/app/api/evidence/route.ts

RUN mkdir -p /home/vane/data \
    && yarn build

FROM node:24.5.0-slim AS runtime

WORKDIR /home/vane
ENV NODE_ENV=production HOSTNAME=0.0.0.0 PORT=3000 SEARXNG_API_URL=http://searxng:8080

COPY --from=builder /home/vane/public ./public
COPY --from=builder /home/vane/.next/static ./public/_next/static
COPY --from=builder /home/vane/.next/standalone ./
COPY --from=builder /home/vane/data ./data
COPY --from=builder /home/vane/drizzle ./drizzle

RUN mkdir -p /home/vane/uploads

EXPOSE 3000
CMD ["node", "server.js"]
