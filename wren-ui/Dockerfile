FROM node:18-bookworm-slim AS base

# Install required packages
RUN apt-get update && apt-get install -y curl && rm -rf /var/lib/apt/lists/*

# Next.js collects completely anonymous telemetry data about general usage.
# Learn more here: https://nextjs.org/telemetry
# Uncomment the following line in case you want to disable telemetry during the build.
ENV NEXT_TELEMETRY_DISABLED 1
ENV NODE_ENV production

WORKDIR /app

# Enable corepack to manage yarn versions and set the correct yarn version
RUN corepack enable
COPY .yarnrc.yml package.json yarn.lock ./
COPY .yarn/releases/yarn-4.5.3.cjs .yarn/releases/yarn-4.5.3.cjs
RUN corepack prepare yarn@4.5.3 --activate

FROM base AS deps
WORKDIR /app

# Install dependencies based on the preferred package manager
RUN yarn install --immutable
RUN yarn add sharp

# Rebuild the source code only when needed
FROM base AS builder
WORKDIR /app
ARG NEXT_PUBLIC_NEW_CHARTS_TAB_ENABLED=false
ARG NEXT_PUBLIC_SMART_CHARTS_ENABLED=false
ARG NEXT_PUBLIC_SMART_CHARTS_GEO_ENABLED=false
ARG NEXT_PUBLIC_FORECAST_ENABLED=false
ARG NEXT_PUBLIC_REPORT_TAB_ENABLED=false
ARG NEXT_PUBLIC_REPORTS_TAB_ENABLED=false
ARG NEXT_PUBLIC_FULL_REPORT_TAB_ENABLED=false
ARG NEXT_PUBLIC_FULL_REPORTS_PAGE_ENABLED=false
ARG NEXT_PUBLIC_DRILL_DOWN_ENABLED=false
ARG NEXT_PUBLIC_DRILL_DOWNS_PAGE_ENABLED=false
ARG NEXT_PUBLIC_SUPPLY_CHAIN_ENABLED=false
ARG NEXT_PUBLIC_AUTH_REQUIRED=false
ARG NEXT_PUBLIC_ALLOW_SIGNUP=false
ARG NEXT_PUBLIC_AMOUNT_FORMAT_ENABLED=true
ARG NEXT_PUBLIC_DEFAULT_CURRENCY_SYMBOL=
ARG NEXT_PUBLIC_AMOUNT_DECIMALS=2
ARG NEXT_PUBLIC_NUMBER_DECIMALS=2
ARG NEXT_PUBLIC_DATE_FORMAT_ENABLED=true
ARG NEXT_PUBLIC_DATE_FORMAT=YYYY-MM-DD
ARG NEXT_PUBLIC_DATETIME_FORMAT="YYYY-MM-DD HH:mm"
ARG NEXT_PUBLIC_DATE_SHOW_TIME=false
ENV NEXT_PUBLIC_NEW_CHARTS_TAB_ENABLED=${NEXT_PUBLIC_NEW_CHARTS_TAB_ENABLED}
ENV NEXT_PUBLIC_SMART_CHARTS_ENABLED=${NEXT_PUBLIC_SMART_CHARTS_ENABLED}
ENV NEXT_PUBLIC_SMART_CHARTS_GEO_ENABLED=${NEXT_PUBLIC_SMART_CHARTS_GEO_ENABLED}
ENV NEXT_PUBLIC_FORECAST_ENABLED=${NEXT_PUBLIC_FORECAST_ENABLED}
ENV NEXT_PUBLIC_REPORT_TAB_ENABLED=${NEXT_PUBLIC_REPORT_TAB_ENABLED}
ENV NEXT_PUBLIC_REPORTS_TAB_ENABLED=${NEXT_PUBLIC_REPORTS_TAB_ENABLED}
ENV NEXT_PUBLIC_FULL_REPORT_TAB_ENABLED=${NEXT_PUBLIC_FULL_REPORT_TAB_ENABLED}
ENV NEXT_PUBLIC_FULL_REPORTS_PAGE_ENABLED=${NEXT_PUBLIC_FULL_REPORTS_PAGE_ENABLED}
ENV NEXT_PUBLIC_DRILL_DOWN_ENABLED=${NEXT_PUBLIC_DRILL_DOWN_ENABLED}
ENV NEXT_PUBLIC_DRILL_DOWNS_PAGE_ENABLED=${NEXT_PUBLIC_DRILL_DOWNS_PAGE_ENABLED}
ENV NEXT_PUBLIC_SUPPLY_CHAIN_ENABLED=${NEXT_PUBLIC_SUPPLY_CHAIN_ENABLED}
ENV NEXT_PUBLIC_AUTH_REQUIRED=${NEXT_PUBLIC_AUTH_REQUIRED}
ENV NEXT_PUBLIC_ALLOW_SIGNUP=${NEXT_PUBLIC_ALLOW_SIGNUP}
ENV NEXT_PUBLIC_AMOUNT_FORMAT_ENABLED=${NEXT_PUBLIC_AMOUNT_FORMAT_ENABLED}
ENV NEXT_PUBLIC_DEFAULT_CURRENCY_SYMBOL=${NEXT_PUBLIC_DEFAULT_CURRENCY_SYMBOL}
ENV NEXT_PUBLIC_AMOUNT_DECIMALS=${NEXT_PUBLIC_AMOUNT_DECIMALS}
ENV NEXT_PUBLIC_NUMBER_DECIMALS=${NEXT_PUBLIC_NUMBER_DECIMALS}
ENV NEXT_PUBLIC_DATE_FORMAT_ENABLED=${NEXT_PUBLIC_DATE_FORMAT_ENABLED}
ENV NEXT_PUBLIC_DATE_FORMAT=${NEXT_PUBLIC_DATE_FORMAT}
ENV NEXT_PUBLIC_DATETIME_FORMAT=${NEXT_PUBLIC_DATETIME_FORMAT}
ENV NEXT_PUBLIC_DATE_SHOW_TIME=${NEXT_PUBLIC_DATE_SHOW_TIME}
COPY --from=deps /app/node_modules ./node_modules
COPY public ./public
COPY src ./src
COPY .eslintrc.json ./
COPY .eslintignore ./
COPY .prettierrc ./
COPY next.config.js ./
COPY tsconfig.json ./

RUN yarn build

# Production image, copy all the files and run next
FROM base AS runner
WORKDIR /app

COPY --from=builder /app/public ./public

# Set the correct permission for prerender cache
RUN mkdir .next

# Automatically leverage output traces to reduce image size
# https://nextjs.org/docs/advanced-features/output-file-tracing
COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static
COPY migrations ./migrations
COPY knexfile.js ./knexfile.js

# Copy knex and its dependencies from builder to runner
COPY --from=builder /app/node_modules/knex ./node_modules/knex
COPY --from=builder /app/node_modules/rechoir ./node_modules/rechoir
COPY --from=builder /app/node_modules/resolve ./node_modules/resolve
COPY --from=builder /app/node_modules/is-core-module ./node_modules/is-core-module
COPY --from=builder /app/node_modules/hasown ./node_modules/hasown
COPY --from=builder /app/node_modules/function-bind ./node_modules/function-bind
COPY --from=builder /app/node_modules/interpret ./node_modules/interpret
COPY --from=builder /app/node_modules/resolve-from ./node_modules/resolve-from
COPY --from=builder /app/node_modules/tildify ./node_modules/tildify
COPY --from=builder /app/node_modules/getopts ./node_modules/getopts
COPY --from=builder /app/node_modules/escalade/sync ./node_modules/escalade/sync
COPY --from=builder /app/node_modules/.yarn-state.yml ./node_modules/.yarn-state.yml

EXPOSE 3000

ENV PORT 3000

# server.js is created by next build from the standalone output
# https://nextjs.org/docs/pages/api-reference/next-config-js/output
CMD yarn knex migrate:latest && HOSTNAME="0.0.0.0" node server.js
