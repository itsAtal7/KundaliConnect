# DOCKER SETUP

Phase 1 stack: PostgreSQL 16, Redis 7, Django/DRF (Gunicorn), Celery worker, Celery beat, and an nginx container serving the built React SPA and proxying `/api`, `/admin`, `/healthz`, `/readyz` and `/ws`.

Everything runs through Compose; no host installs beyond Docker + Docker Compose.

---

## 1. First run

```bash
cd astro-platform
cp .env.example .env          # then set DJANGO_SECRET_KEY
docker compose up -d --build
docker compose logs -f backend
```

Open <http://localhost:8080>. The backend container runs migrations and `seed_catalogue` before starting Gunicorn, so the shop grid and product pages work immediately.

Create the first platform administrator:

```bash
docker compose exec backend python manage.py createsuperadmin \
  --email admin@example.com --password 'a-strong-password' --name 'Platform Admin'
```

---

## 2. Services and ports

| Service | Image / build | Port (host → container) | Purpose |
|---|---|---|---|
| `db` | `postgres:16-alpine` | internal 5432 | PostgreSQL 16 data |
| `redis` | `redis:7-alpine` | internal 6379 | cache, Celery broker/result |
| `backend` | `infra/backend.Dockerfile` | internal 8000 | Gunicorn (`config.wsgi`) |
| `worker` | same image | — | `celery -A config worker` |
| `beat` | same image | — | `celery -A config beat` |
| `nginx` | `infra/frontend.Dockerfile` | `8080:80` | SPA + reverse proxy |

Health: `curl http://localhost:8080/healthz` and `/readyz` (readiness checks Postgres and the cache; it returns 503 if either is down). Compose healthchecks gate `backend`, `worker` and `beat` on Postgres and Redis being ready.

---

## 3. Environment

Copy `.env.example` and fill values; Compose also supplies sane development defaults for every variable.

| Variable | Purpose |
|---|---|
| `DJANGO_SETTINGS_MODULE` | `config.settings.dev` in Compose |
| `DJANGO_SECRET_KEY` | signing key (also the JWT key); **must** be set for production |
| `DJANGO_ALLOWED_HOSTS` | comma-separated hosts |
| `DJANGO_DB_ENGINE` | `postgres` for Compose, `sqlite` for a host-only run |
| `POSTGRES_*` | database name/user/password/host/port |
| `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | Redis databases 1 and 2 |
| `FRONTEND_URL` | used in verification/reset email links |
| `JWT_ACCESS_MINUTES`, `JWT_REFRESH_DAYS` | token lifetimes |
| `FERNET_KEYS` | comma-separated Fernet keys for sensitive fields; first encrypts, all decrypt |

`config.settings.prod` refuses to start without `DJANGO_SECRET_KEY`. Production also enables secure cookies, HSTS and proxy SSL headers — terminate TLS at your load balancer and forward `X-Forwarded-Proto`.

---

## 4. Common commands

```bash
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py makemigrations --check --dry-run
docker compose exec backend python manage.py seed_catalogue
docker compose exec backend python manage.py createsuperadmin --email ... --password ...
docker compose exec backend python manage.py test
docker compose logs -f worker
docker compose down            # keep volumes
docker compose down -v         # drop the database volume
```

Rebuild after dependency or Dockerfile changes:

```bash
docker compose build backend nginx
docker compose up -d
```

---

## 5. Switching the frontend build

`nginx` is built from `infra/frontend.Dockerfile`: Bun builds the SPA into `/app/dist`, then nginx serves it with SPA fallback and cache headers for `/assets/`. The proxy passes `/api/` to `backend:8000`; the SPA calls relative `/api/v1` URLs, so no CORS or base-URL configuration is needed in production.

For local frontend development run Vite outside Docker (`cd frontend && bun run dev`) against a backend on `127.0.0.1:8000`; the Vite dev server proxies `/api`.

---

## 6. Verified vs not verified

- `docker compose config` validates the compose file.
- The backend test suite runs on in-memory SQLite; it does not exercise the Postgres container.
- Full `docker compose up --build` has **not** been run as part of Phase 1. Before claiming the stack works end to end, run it and confirm: `backend` migrates + serves, `nginx` serves the shop grid, `/readyz` reports `database: true`, and the worker logs `common.ping` when invoked from `manage.py shell`.
