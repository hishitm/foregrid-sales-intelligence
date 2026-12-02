# Discovery notes: Business Intelligence & Sales Forecasting

## Workspace and data status

- The workspace had no application source, data files, schemas, or local `AGENTS.md` instructions. It contains only `work/` and `outputs/`.
- There is no company dataset available to profile. No CRM or warehouse account was connected in this workspace, so private business data could not be queried.
- Public references do not substitute for the user's actual data. The backend should retain source rows and require explicit date, target, and series mappings before forecasting.

## Sources reviewed

| Source | What it contributes | Limits |
|---|---|---|
| [M5 daily retail dataset card](https://huggingface.co/datasets/skforecast/m5_daily) | Long-form grain: one product/store/day series row; product, department, category, store, state, units sold, price, events and SNAP covariates; about 60 million rows. Useful for hierarchy and volume planning. | Large public competition data; not evidence of this user's schema or business rules. |
| [Microsoft Superstore forecasting tutorial](https://learn.microsoft.com/en-us/fabric/data-science/sales-forecasting) | Order-line fields such as order date, product, category, region, sales, quantity, discount and profit; demonstrates EDA, forecasting, model tracking and visualization. | Transaction grain must be aggregated before time-series forecasting. |
| [E2E Time Series Forecasting & Analytics System](https://github.com/Muh76/E2E-Time-Series-Forecasting-Analytics-System) | End-to-end Rossmann example: ETL, data validation, shared feature code for training/serving, baseline plus LightGBM, recursive horizons, rolling-origin backtests, model metadata. | Rossmann is store/day and this repository is a project example, not a universal template. Its simple residual interval and MAPE are not generally reliable for every demand distribution. |
| [PostgreSQL row security docs](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) | Database row policies can restrict reads and writes per user/tenant; without a policy, enabled RLS defaults to deny. | Requires authenticated identity and policies to be correctly wired; schema alone does not provide security. |
| [Timescale `time_bucket` docs](https://docs.timescale.com/api/latest/hyperfunctions/time_bucket/) | Time bucketing requires explicit timezone and bucket alignment decisions; daylight-saving transitions can produce irregular bucket sizes. | TimescaleDB is optional; a first backend can use standard PostgreSQL dates. |
| [FastAPI background tasks docs](https://fastapi.tiangolo.com/tutorial/background-tasks/) | FastAPI can return while lightweight work continues; docs describe file processing as a use case. | Long-running or heavy training should move to a durable worker/queue, not an in-process task. |
| [MLflow Model Registry docs](https://mlflow.org/docs/latest/ml/model-registry/) | Model lineage, versions, aliases, metadata, and promotion controls. | Add when model training and promotion are implemented; avoid claiming registry governance before it is deployed. |
| [Hierarchical forecasting study](https://www.mdpi.com/1099-4300/21/4/436) | Forecasts across product/category/store levels can be incoherent unless reconciled; temporal rolling-origin evaluation supports operational comparison. | Reconciliation method should be chosen against the actual business hierarchy and objective. |

## Design decisions for the first backend slice

1. Preserve uploaded source rows and import provenance; never silently discard malformed rows.
2. Profile the dataset first: shape, inferred types, missing values, duplicates, date coverage, numeric ranges, and candidate dimensions.
3. Keep raw upload and normalized sales observations separate. Require the user to map date, target and optional series/dimension columns before modeling.
4. Model sales as a time-indexed fact with configurable grain, then support store/product/category aggregations instead of hard-coding a store-only assumption.
5. Forecasting must compare against a seasonal-naive baseline and use chronological rolling-origin evaluation. Feature generation at forecast time must not use future-unknown fields.
6. Keep LLM use on the explanation/analysis side. Forecast values must come from auditable statistical/ML code, with model and data lineage.
7. Treat the product as a shared B2B service: each customer is an organization, organization API keys are stored hashed, and dataset/import/model/forecast operations are scoped to the authenticated organization.
8. Normalize configured time series into PostgreSQL observations keyed by dataset, import, series and date. Keep the original upload as the source artifact and retain the import hash and row-quality counts.
9. Require an explicit IANA timezone and missing-period policy. Missing intervals are rejected by default; zero-fill is available only when the customer confirms that an absent row means zero activity.
10. Train a global gradient-boosting candidate on scale-normalized series with a chronological holdout, compare it with seasonal naive, store a versioned artifact, and require explicit promotion before it becomes the default model.

## Open inputs before using real business data

- Actual CSV/XLSX/Parquet export or connected source (HubSpot/Zoho/warehouse/other).
- Business target: revenue, units, orders, margin, or another measure.
- Forecast grain and horizon (e.g. product-store-day for 30 days).
- Currency, timezone, returns/cancellations policy, and planned promotion/price availability.

## Current implementation boundary

The API, relational schema, import profiler/normalizer, seasonal-naive baseline, model training, model versioning and customer-level access key are implemented as a local development slice. Imports, profiling and model training run synchronously. Artifacts and raw files use local storage; API-level organization scoping is in place, while database RLS, user roles, rate limits and shared production object storage remain necessary before hosted multi-customer deployment.
