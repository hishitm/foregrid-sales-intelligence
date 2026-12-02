# Foregrid

**A multi-company business intelligence and sales forecasting project.** Foregrid turns sales exports into profiled, normalized time series that teams can inspect, model, and forecast.

[Live app](https://foregrid-sales-intelligence.onrender.com/) · [Source code](https://github.com/hishitm/foregrid-sales-intelligence) · [Interactive API docs](https://foregrid-sales-intelligence.onrender.com/docs)

## Project overview

Foregrid demonstrates an end-to-end forecasting workflow for businesses that sell through products, locations, or other distinct series:

1. Create a company workspace and upload CSV or Parquet sales history.
2. Profile the data before modeling: fields, missingness, duplicates, date coverage, and value ranges.
3. Map the date, sales measure, series identifiers, timezone, and missing-period policy.
4. Normalize the source into time-series observations while retaining import lineage.
5. Compare candidate forecasting algorithms with chronological validation and a seasonal-naive baseline.
6. Review and promote a model explicitly, then generate and export a forecast.

The public site includes an **About Foregrid** section with the project scope and technology overview. The live application has a public landing page; visitors create their own workspace to use the private forecasting workspace. The API schema is available at `/docs`.

## Forecasting approach

The trainer compares HistGradientBoosting, Random Forest, and Ridge regression using lag, seasonal, rolling-window, and calendar features. It selects the candidate with the best pooled WAPE across expanding walk-forward validation windows when enough history is available; shorter histories fall back to a chronological holdout. The seasonal-naive model provides a transparent reference. A candidate must be reviewed and promoted before it becomes the default model.

Validation evidence and reproduction notes for a public retail benchmark are documented in [the UCI Online Retail evaluation](work/model_accuracy_uci_online_retail.md). In a separate live acceptance run on synthetic data, Foregrid profiled and normalized 240 rows across two series, rejected zero rows, trained a candidate with validation MAE 3.12 versus 5.55 for the baseline, and generated 60 predictions for a 30-day horizon. Those figures describe that synthetic run only; they are not a general accuracy guarantee.

## Architecture

```mermaid
flowchart LR
  B[Browser workspace] --> A[FastAPI application]
  A --> P[(PostgreSQL)]
  A --> Q[Durable job queue]
  Q --> W[Background worker]
  W --> S[Profile and normalize]
  W --> M[Train and validate models]
  A --> F[Forecast and backtest API]
  S --> P
  M --> P
  F --> P
  W --> O[(Private object storage)]
```

The frontend is served by FastAPI from `frontend/`; no separate frontend build is required. PostgreSQL stores tenant-scoped datasets, imports, observations, model versions, forecast runs, and durable jobs. Production raw uploads and model artifacts use private object storage. Tenant checks in the API are backed by PostgreSQL row-level security.

### Main technologies

- **Backend:** Python, FastAPI, SQLAlchemy, Alembic
- **Data and modeling:** PostgreSQL, pandas, scikit-learn, joblib
- **Frontend:** semantic HTML, responsive CSS, and vanilla JavaScript
- **Hosting:** Render web service and Supabase PostgreSQL/private storage

## Run locally

Requirements: Python 3.11 or newer and Docker Compose.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
docker compose up -d db
alembic upgrade head
uvicorn app.main:app --reload
```

Open [http://localhost:8000](http://localhost:8000) for the site, [http://localhost:8000/docs](http://localhost:8000/docs) for the API schema, and [http://localhost:8000/health/ready](http://localhost:8000/health/ready) for the readiness check.

For macOS or Linux, activate the environment with `source .venv/bin/activate` instead of the PowerShell command. Local uploads and artifacts are stored under `work/` and are ignored by Git.

## Run the backend checks

```sh
python -m unittest discover -s tests -v
```

The tests cover organization setup, uploads, profiling, mapping, ingestion, forecasting, backtests, model promotion, tenant isolation, and deletion using an isolated SQLite database. A PostgreSQL integration check is still required when changing migrations or production database behavior.

## Security and data handling

- Organization API keys are shown once, stored as hashes, and sent to the API in the `X-API-Key` header.
- Dataset operations are scoped to the authenticated organization; PostgreSQL row-level security provides a second tenant boundary.
- Production configuration uses server-side environment variables. Never commit `.env`, database credentials, API keys, service-role keys, uploads, or trained artifacts.
- The app currently uses organization API keys rather than named user accounts, member invitations, or role-based access control.

See [`.env.example`](.env.example) for configuration names and placeholder values. Do not put production secrets in this file.

## Repository map

```text
app/                 API, database models, ingestion, forecasting, storage, workers
frontend/            Public landing page and authenticated workspace UI
migrations/          Alembic schema history
supabase/migrations/ PostgreSQL roles, row-level security, storage, and job policies
tests/               Backend workflow and security checks
work/                Research and model evaluation notes
```

## Current scope and limitations

Foregrid is a portfolio and product prototype. Forecast quality depends on the history, selected grain, and validation window. The included retail evaluation covers one public retailer and does not prove performance for other businesses. The hosted demo runs on Render's free plan and may take a short time to wake after inactivity. Named users, organization roles, invitations, and a full production support process are not implemented.

## License

No license has been added. Contact the repository owner before reusing or redistributing this source.
