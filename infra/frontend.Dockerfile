FROM oven/bun:1 AS build

WORKDIR /app
COPY frontend/package.json frontend/bun.lock* /app/
RUN bun install --frozen-lockfile || bun install

COPY frontend/ /app/
RUN bun run build

FROM nginx:1.27-alpine

COPY infra/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80
