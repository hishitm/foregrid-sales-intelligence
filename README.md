# Foregrid — Business Intelligence & Sales Forecasting

Customer-facing sales intelligence site and multi-company service for inspecting each business's sales data, configuring its grain, and building auditable forecasts. Each company has its own API key; dataset operations are scoped to that company. This workspace did not contain customer business data, so the site profiles each company's upload before any model is trained.

The database is shared across organizations. Tenant ownership is checked by the API and enforced again by PostgreSQL row-level security under a restricted `foregrid_app` role. Each uploaded dataset, normalized fact, model version and forecast run stays associated with its owning organization.

## Discovery

See [work/RESEARCH.md](work/RESEARCH.md) for online source review, observed data schemas, limitations, and the resulting design decisions.

## Local start

1. Create a virtual environment and install `requirements.txt`.
2. Copy `.env.example` to `.env` if you need to change defaults.
3. Start PostgreSQL with `docker compose up -d db`.
4. Apply the initial schema with `alembic upgrade head`.
5. Run `uvicorn app.main:app --reload` from the repository root.
6. Open `http://localhost:8000` for the customer site or `/docs` for the API schema.

## Backend regression checks

Run `python -m unittest discover -s tests -v` to exercise the organization, upload, profiling, mapping, ingestion, forecast, backtest, model promotion, tenant isolation, and deletion flows against an isolated SQLite database. This checks application behavior without requiring a local PostgreSQL server; run a separate PostgreSQL integration pass before production deployment.

Organization creation now has a database-backed fixed-window limit (5 attempts per client IP per hour by default), shared across app workers. Production startup requires PostgreSQL, a 32-character `RATE_LIMIT_SECRET`, and explicit HTTPS `CORS_ORIGINS`. When running behind a reverse proxy, configure Uvicorn to trust forwarded client IP headers only from that proxy; signup limits use the ASGI client address.

The hosted Supabase project `foregrid-production` (`zsifejspdqcgqqqouits`, `ap-south-1`) has the application schema, tenant RLS, durable job table, worker role, and private `foregrid-private` storage bucket applied. Production uses the database URL from the Supabase project's Connect panel in server-side `DATABASE_URL`. It also needs `SUPABASE_URL` and the server-only `SUPABASE_SERVICE_ROLE_KEY` in the hosting provider's secret store. Never send these values to the browser. The API switches PostgreSQL sessions to restricted roles and scopes customer requests to their organization.

In local development, uploaded files and model artifacts use `work/uploads/` and `work/artifacts/`. In production, files and model artifacts use the private Supabase bucket. Profiling, ingestion and model training use a durable Postgres queue with leases, retries, and a worker thread started by the API service; a process restart leaves queued or expired work recoverable.

## Initial API workflow

1. A customer calls `POST /api/v1/organizations` with a company name and unique slug. The response includes an API key exactly once.
2. Send that key as `X-API-Key` on subsequent requests. `GET /api/v1/organizations/me` returns the active company.
3. `POST /api/v1/datasets` to create a dataset for that company.
4. `POST /api/v1/datasets/{id}/uploads` with CSV or Parquet.
5. `POST /api/v1/datasets/{id}/imports/{import_id}/profile` to inspect row count, duplicate rows, missingness, types, samples, date coverage and numeric ranges.
6. Review the profile, then `PATCH /api/v1/datasets/{id}/mapping` with date, target, series dimensions, frequency, the source timezone, and a missing-period policy. The default rejects gaps; select `zero` only if an absent row really means no sales.
7. `POST /api/v1/datasets/{id}/imports/{import_id}/ingest` to normalize mapped records into PostgreSQL facts and preserve import lineage.
8. `POST /api/v1/datasets/{id}/models/train` to fit a global gradient-boosted model and compare it with seasonal-naive on a time-ordered validation split.
9. Promote a reviewed candidate with `POST /api/v1/datasets/{id}/models/{model_version_id}/promote`, then call `POST /api/v1/datasets/{id}/forecast`. Without a promoted model the service returns the seasonal-naive baseline. `POST /api/v1/datasets/{id}/backtest` reports baseline rolling-origin metrics.

The site presents this flow through an organization onboarding screen, overview dashboard, dataset/import profiler and mapper, model registry, forecast builder, backtest metrics, CSV export, and company settings. It is served by FastAPI from `frontend/` at the same origin as the API, so no separate frontend build or API proxy is required.

Example onboarding request:

```http
POST /api/v1/organizations
Content-Type: application/json

{"name": "Northstar Retail", "slug": "northstar-retail"}
```

The response includes `api_key` once. Keep it in the customer's secret store. Rotate it with `POST /api/v1/organizations/me/api-key/rotate` if it is lost or exposed.

The service currently authenticates companies with one-time-shown organization API keys; user accounts, team member roles, key expiry/revocation history, and an invitation flow are not implemented. Signup is IP rate limited, but a production launch also needs abuse monitoring and an operational recovery path. Candidate model metrics and the seasonal-naive comparison are saved for review; promotion remains an explicit customer action. API and frontend deployment still require a GitHub repository and server-side secrets in the selected hosting environment.
