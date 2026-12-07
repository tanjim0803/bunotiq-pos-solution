# BunotiQ Pharmacy POS — frontend image
#
# Build context is `frontend/`, so this Dockerfile is invoked with:
#   docker compose -f infra/compose.yaml build frontend
#
# Next.js 16 standalone output. The build runs `next build`, which
# produces a self-contained server with only the files it actually needs
# — a full `node_modules` in the runtime image is ~500 MB of files the
# server never loads.
#
# The image is **non-root** (spec §10, security-review §8), and it runs as
# the `nextjs` user that Next.js's own output expects.

# --- Stage 1: dependencies ---------------------------------------------------
FROM node:22-bookworm-slim AS deps

ENV NPM_CONFIG_UPDATE_NOTIFIER=false \
    NPM_CONFIG_FUND=false \
    NPM_CONFIG_AUDIT=false

WORKDIR /app

# The lockfile is copied on its own so that the dependency layer is cached
# until the lockfile itself changes. A `COPY . .` here would invalidate the
# layer on every source edit.
COPY package.json package-lock.json ./

RUN npm ci


# --- Stage 2: build ----------------------------------------------------------
FROM node:22-bookworm-slim AS builder

ENV NEXT_TELEMETRY_DISABLED=1

WORKDIR /app

COPY --from=deps /app/node_modules ./node_modules
COPY . .

# `output: "standalone"` is set through the environment here rather than
# unconditionally in `next.config.ts`, so that the **development** server
# is unaffected — it does not produce a standalone bundle.
ENV NEXT_OUTPUT=standalone
RUN npm run build


# --- Stage 3: runtime --------------------------------------------------------
FROM node:22-bookworm-slim AS runtime

ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000 \
    HOSTNAME=0.0.0.0

# The `nextjs` user exists in the base image already (uid 1001). It is
# used rather than a new one so that the standalone output's own
# expectations about the user are met.
WORKDIR /app

# The standalone output: the server, the traced dependencies, and the
# static assets. Nothing else is copied in.
COPY --from=builder --chown=nextjs:nextjs /app/.next/standalone ./
COPY --from=builder --chown=nextjs:nextjs /app/.next/static ./.next/static
COPY --from=builder --chown=nextjs:nextjs /app/public ./public

USER nextjs

EXPOSE 3000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD node -e "require('http').get('http://127.0.0.1:3000/', r => process.exit(r.statusCode < 500 ? 0 : 1)).on('error', () => process.exit(1))"

CMD ["node", "server.js"]
