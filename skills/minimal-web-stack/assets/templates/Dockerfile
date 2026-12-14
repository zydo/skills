FROM node:{{NODE_MAJOR}}-slim AS build
WORKDIR /app
RUN npm install -g pnpm@{{PNPM_VERSION}}
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile
COPY . .
ARG RENDER_GIT_COMMIT
ENV NEXT_TELEMETRY_DISABLED=1
RUN --mount=type=secret,id=actions.key \
    if [ -s /run/secrets/actions.key ]; then export NEXT_SERVER_ACTIONS_ENCRYPTION_KEY="$(cat /run/secrets/actions.key)"; \
    elif [ -n "$RENDER_GIT_COMMIT" ]; then echo "Configure actions.key before deploying" >&2; exit 1; fi; \
    pnpm build
FROM node:{{NODE_MAJOR}}-slim AS runtime
WORKDIR /app
ENV NODE_ENV=production HOSTNAME=0.0.0.0
COPY --from=build --chown=node:node /app/.next/standalone ./
COPY --from=build /app/.next/static ./.next/static
COPY --from=build /app/public ./public
# if db
COPY --from=build /app/dist ./dist
COPY --from=build /app/drizzle ./drizzle
# endif
USER node
CMD ["node", "server.js"]
