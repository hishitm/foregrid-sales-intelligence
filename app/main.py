import hashlib
import hmac
import json
import math
import re
import secrets
import shutil
import time
from hmac import compare_digest
from pathlib import Path
from uuid import uuid4

import pandas as pd
from fastapi import Depends, FastAPI, File, Header, HTTPException, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import case, select, text
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app import storage
from app.forecasting import SEASON_LENGTH, load_artifact, recursive_forecast, save_artifact, train_global_model
from app.ingestion import ingest_import
from app.models import BackgroundJob, DataImport, Dataset, ForecastRun, ModelVersion, Organization, RateLimitBucket, SalesObservation
from app.schemas import (BacktestRequest, DatasetCreate, DatasetRead, ForecastRequest, MappingUpdate,
                         OrganizationCreate, OrganizationCreated, OrganizationRead, TrainingRequest)

settings = get_settings()
app = FastAPI(title=settings.app_name, version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-API-Key"],
)


@app.on_event("startup")
def start_durable_worker() -> None:
    if settings.worker_enabled:
        from app.worker import start_worker
        app.state.worker_stop = start_worker()


@app.on_event("shutdown")
def stop_durable_worker() -> None:
    stop_event = getattr(app.state, "worker_stop", None)
    if stop_event is not None:
        stop_event.set()


@app.get("/health/live", tags=["system"])
def live() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/ready", tags=["system"])
def ready(db: Session = Depends(get_db)) -> dict[str, str]:
    from sqlalchemy import text

    db.execute(text("SELECT 1"))
    return {"status": "ready", "database": "connected"}


def _api_key_hash(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def _mapping_signature(mapping: dict) -> str:
    encoded = json.dumps(mapping, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _enforce_signup_rate_limit(db: Session, client_ip: str) -> None:
    now = int(time.time())
    window = now // settings.signup_rate_window_seconds
    secret = settings.rate_limit_secret or "foregrid-local-only-rate-limit"
    scope_hash = hmac.new(secret.encode("utf-8"), f"signup:{client_ip}".encode("utf-8"), hashlib.sha256).hexdigest()
    values = {"scope_hash": scope_hash, "window_start": window, "hits": 1, "updated_at": now}
    dialect = db.get_bind().dialect.name
    if dialect == "postgresql":
        statement = postgres_insert(RateLimitBucket).values(**values)
    elif dialect == "sqlite":
        statement = sqlite_insert(RateLimitBucket).values(**values)
    else:
        raise HTTPException(status_code=503, detail="Signup rate limiting requires PostgreSQL or SQLite")
    hits_for_window = case(
        (RateLimitBucket.window_start == window, RateLimitBucket.hits + 1),
        else_=1,
    )
    statement = statement.on_conflict_do_update(
        index_elements=[RateLimitBucket.scope_hash],
        set_={"window_start": window, "hits": hits_for_window, "updated_at": now},
    ).returning(RateLimitBucket.hits)
    hits = db.execute(statement).scalar_one()
    db.commit()
    if hits > settings.signup_rate_limit:
        retry_after = settings.signup_rate_window_seconds - (now % settings.signup_rate_window_seconds)
        raise HTTPException(
            status_code=429,
            detail="Too many workspace creation attempts; try again later",
            headers={"Retry-After": str(retry_after)},
        )


def get_current_organization(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    db: Session = Depends(get_db),
) -> Organization:
    if not x_api_key:
        raise HTTPException(status_code=401, detail="Provide an organization API key in X-API-Key")
    key_hash = _api_key_hash(x_api_key)
    if db.get_bind().dialect.name == "postgresql":
        organization_id = db.execute(
            text("SELECT public.lookup_organization_for_api_key(:key_hash)"),
            {"key_hash": key_hash},
        ).scalar_one_or_none()
        if organization_id is None:
            raise HTTPException(status_code=401, detail="Invalid organization API key")
        db.execute(
            # Keep the tenant context through commits in multi-step requests;
            # get_db clears it whenever this pooled connection is checked out.
            text("SELECT set_config('app.current_organization_id', :organization_id, false)"),
            {"organization_id": organization_id},
        )
    organization = db.scalar(select(Organization).where(Organization.api_key_hash == key_hash))
    if organization is None or not compare_digest(organization.api_key_hash, _api_key_hash(x_api_key)):
        raise HTTPException(status_code=401, detail="Invalid organization API key")
    return organization


def _owned_dataset(dataset_id: str, organization: Organization, db: Session) -> Dataset:
    dataset = db.scalar(select(Dataset).where(Dataset.id == dataset_id, Dataset.organization_id == organization.id))
    if dataset is None:
        raise HTTPException(status_code=404, detail="Dataset not found")
    return dataset


def _enqueue_job(
    db: Session, organization: Organization, dataset: Dataset,
    record: DataImport | None, job_type: str, payload: dict | None = None,
) -> dict:
    statement = select(BackgroundJob).where(
        BackgroundJob.organization_id == organization.id,
        BackgroundJob.dataset_id == dataset.id,
        BackgroundJob.job_type == job_type,
        BackgroundJob.status.in_(["queued", "running"]),
    )
    if record is not None:
        statement = statement.where(BackgroundJob.import_id == record.id)
    active = db.scalar(statement.order_by(BackgroundJob.created_at.desc()).limit(1))
    if active is not None:
        return {"job_id": active.id, "status": active.status, "job_type": active.job_type}
    job = BackgroundJob(
        organization_id=organization.id,
        dataset_id=dataset.id,
        import_id=record.id if record else None,
        job_type=job_type,
        payload=payload or {},
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return {"job_id": job.id, "status": job.status, "job_type": job.job_type}


@app.get("/api/v1/jobs/{job_id}", tags=["jobs"])
def get_job_status(
    job_id: str,
    db: Session = Depends(get_db),
    organization: Organization = Depends(get_current_organization),
) -> dict:
    job = db.scalar(select(BackgroundJob).where(
        BackgroundJob.id == job_id,
        BackgroundJob.organization_id == organization.id,
    ))
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return {"job_id": job.id, "job_type": job.job_type, "status": job.status,
            "attempts": job.attempts, "result": job.result, "error": job.error,
            "created_at": job.created_at, "updated_at": job.updated_at}


@app.post("/api/v1/organizations", response_model=OrganizationCreated, status_code=201, tags=["organizations"])
def create_organization(
    payload: OrganizationCreate,
    db: Session = Depends(get_db),
    request: Request = None,
) -> dict:
    _enforce_signup_rate_limit(db, request.client.host if request and request.client else "local")
    if db.scalar(select(Organization.id).where(Organization.slug == payload.slug)):
        raise HTTPException(status_code=409, detail="Organization slug is already in use")
    raw_key = "bi_live_" + secrets.token_urlsafe(32)
    organization = Organization(
        name=payload.name,
        slug=payload.slug,
        api_key_hash=_api_key_hash(raw_key),
        api_key_prefix=raw_key[:16],
    )
    if db.get_bind().dialect.name == "postgresql":
        # Creation is allowed by the dedicated signup INSERT policy; establish
        # scope now so the post-commit refresh is still visible under RLS.
        db.execute(
            text("SELECT set_config('app.current_organization_id', :organization_id, false)"),
            {"organization_id": organization.id},
        )
    db.add(organization)
    try:
        # Materialize Python-side defaults before building the response. A
        # refresh after commit can run on a different transaction-pooler
        # connection, where the organization scope is no longer available.
        db.flush()
        created = {
            "id": organization.id,
            "name": organization.name,
            "slug": organization.slug,
            "plan": organization.plan,
            "created_at": organization.created_at,
            "api_key": raw_key,
        }
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Organization slug is already in use") from exc
    return created


@app.get("/api/v1/organizations/me", response_model=OrganizationRead, tags=["organizations"])
def organization_me(organization: Organization = Depends(get_current_organization)) -> Organization:
    return organization


@app.post("/api/v1/organizations/me/api-key/rotate", tags=["organizations"])
def rotate_api_key(
    db: Session = Depends(get_db),
    organization: Organization = Depends(get_current_organization),
) -> dict[str, str]:
    raw_key = "bi_live_" + secrets.token_urlsafe(32)
    organization.api_key_hash = _api_key_hash(raw_key)
    organization.api_key_prefix = raw_key[:16]
    db.commit()
    return {"api_key": raw_key, "message": "Store this key securely; it will not be shown again."}


def _remove_files_under_root(paths: list[str], root: Path) -> int:
    resolved_root = root.resolve()
    failures = 0
    for stored_path in paths:
        target = Path(stored_path).resolve()
        if resolved_root not in target.parents:
            failures += 1
            continue
        try:
            target.unlink(missing_ok=True)
        except OSError:
            failures += 1
    return failures


def _remove_stored_objects(paths: list[str], root: Path) -> int:
    local_paths = [path for path in paths if not storage.is_remote(path)]
    remote_paths = [path for path in paths if storage.is_remote(path)]
    failures = _remove_files_under_root(local_paths, root)
    try:
        storage.delete_references(remote_paths)
    except storage.StorageError:
        failures += 1
    return failures


@app.delete("/api/v1/organizations/me", status_code=204, tags=["organizations"])
def delete_organization(
    db: Session = Depends(get_db),
    organization: Organization = Depends(get_current_organization),
) -> Response:
    datasets = db.scalars(select(Dataset).where(Dataset.organization_id == organization.id)).all()
    dataset_ids = [dataset.id for dataset in datasets]
    file_paths = list(db.scalars(select(DataImport.stored_path).where(DataImport.dataset_id.in_(dataset_ids))).all()) if dataset_ids else []
    artifact_refs = list(db.scalars(select(ModelVersion.artifact_path).where(ModelVersion.dataset_id.in_(dataset_ids))).all()) if dataset_ids else []
    db.delete(organization)
    db.commit()
    failures = _remove_stored_objects(file_paths, settings.upload_dir)
    failures += _remove_stored_objects(artifact_refs, settings.artifact_dir)
    artifact_root = settings.artifact_dir.resolve()
    for dataset_id in dataset_ids:
        artifact_dir = settings.artifact_dir / dataset_id
        target = artifact_dir.resolve()
        if artifact_root in target.parents:
            try:
                shutil.rmtree(target, ignore_errors=False)
            except FileNotFoundError:
                pass
            except OSError:
                failures += 1
        else:
            failures += 1
    if failures:
        # Data rows and keys are already removed; report orphaned files for operator cleanup.
        return Response(status_code=204, headers={"X-Cleanup-Warnings": str(failures)})
    return Response(status_code=204)


@app.post("/api/v1/datasets", response_model=DatasetRead, status_code=201, tags=["datasets"])
def create_dataset(
    payload: DatasetCreate,
    db: Session = Depends(get_db),
    organization: Organization = Depends(get_current_organization),
) -> Dataset:
    dataset = Dataset(organization_id=organization.id, name=payload.name, description=payload.description)
    db.add(dataset)
    db.commit()
    db.refresh(dataset)
    return dataset


@app.get("/api/v1/datasets", response_model=list[DatasetRead], tags=["datasets"])
def list_datasets(
    db: Session = Depends(get_db),
    organization: Organization = Depends(get_current_organization),
) -> list[Dataset]:
    return list(db.scalars(select(Dataset).where(Dataset.organization_id == organization.id).order_by(Dataset.created_at.desc())).all())


@app.get("/api/v1/datasets/{dataset_id}", response_model=DatasetRead, tags=["datasets"])
def get_dataset(
    dataset_id: str,
    db: Session = Depends(get_db),
    organization: Organization = Depends(get_current_organization),
) -> Dataset:
    return _owned_dataset(dataset_id, organization, db)


@app.delete("/api/v1/datasets/{dataset_id}", status_code=204, tags=["datasets"])
def delete_dataset(
    dataset_id: str,
    db: Session = Depends(get_db),
    organization: Organization = Depends(get_current_organization),
) -> Response:
    dataset = _owned_dataset(dataset_id, organization, db)
    file_paths = list(db.scalars(select(DataImport.stored_path).where(DataImport.dataset_id == dataset.id)).all())
    artifact_refs = list(db.scalars(select(ModelVersion.artifact_path).where(ModelVersion.dataset_id == dataset.id)).all())
    db.delete(dataset)
    db.commit()
    failures = _remove_stored_objects(file_paths, settings.upload_dir)
    failures += _remove_stored_objects(artifact_refs, settings.artifact_dir)
    artifact_root = settings.artifact_dir.resolve()
    artifact_dir = (settings.artifact_dir / dataset_id).resolve()
    if artifact_root in artifact_dir.parents:
        try:
            shutil.rmtree(artifact_dir, ignore_errors=False)
        except FileNotFoundError:
            pass
        except OSError:
            failures += 1
    else:
        failures += 1
    headers = {"X-Cleanup-Warnings": str(failures)} if failures else None
    return Response(status_code=204, headers=headers)


@app.post("/api/v1/datasets/{dataset_id}/uploads", status_code=201, tags=["ingestion"])
def upload_dataset_file(
    dataset_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    organization: Organization = Depends(get_current_organization),
) -> dict:
    dataset = _owned_dataset(dataset_id, organization, db)
    filename = Path(file.filename or "upload.csv").name
    if Path(filename).suffix.lower() not in {".csv", ".parquet"}:
        raise HTTPException(status_code=415, detail="Upload a CSV or Parquet file")

    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    import_id = str(uuid4())
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", filename)[:180]
    path = settings.upload_dir / f"{import_id}_{safe_name}"
    digest = hashlib.sha256()
    size = 0
    limit = settings.max_upload_mb * 1024 * 1024
    try:
        with path.open("wb") as output:
            while chunk := file.file.read(1024 * 1024):
                size += len(chunk)
                if size > limit:
                    raise HTTPException(status_code=413, detail=f"File exceeds {settings.max_upload_mb} MB limit")
                digest.update(chunk)
                output.write(chunk)
    except Exception:
        path.unlink(missing_ok=True)
        raise
    finally:
        file.file.close()

    if size == 0:
        path.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail="The uploaded file is empty")

    try:
        stored_reference = storage.put_file(
            path,
            f"{organization.id}/{dataset_id}/imports/{import_id}/{safe_name}",
            "text/csv" if path.suffix.lower() == ".csv" else "application/vnd.apache.parquet",
        )
        if storage.is_remote(stored_reference):
            path.unlink(missing_ok=True)
    except storage.StorageError as exc:
        path.unlink(missing_ok=True)
        raise HTTPException(status_code=502, detail="Could not store the uploaded file securely") from exc

    record = DataImport(
        id=import_id,
        dataset_id=dataset_id,
        original_filename=filename,
        stored_path=stored_reference,
        sha256=digest.hexdigest(),
        byte_size=size,
        status="uploaded",
    )
    db.add(record)
    try:
        db.commit()
    except Exception:
        db.rollback()
        if storage.is_remote(stored_reference):
            try:
                storage.delete_references([stored_reference])
            except storage.StorageError:
                pass
        else:
            path.unlink(missing_ok=True)
        raise
    return {"import_id": record.id, "dataset_id": dataset_id, "status": record.status, "sha256": record.sha256}


def _profile_frame(frame: pd.DataFrame) -> dict:
    columns = []
    date_candidates = []
    target_candidates = []
    dimension_candidates = []
    for name in frame.columns:
        series = frame[name]
        normalized_name = str(name).strip().lower()
        item = {
            "name": str(name),
            "inferred_type": str(series.dtype),
            "null_count": int(series.isna().sum()),
            "null_percent": round(float(series.isna().mean() * 100), 3),
            "distinct_count": int(series.nunique(dropna=True)),
            "sample_values": [None if pd.isna(v) else str(v)[:120] for v in series.dropna().head(5).tolist()],
        }
        if pd.api.types.is_numeric_dtype(series):
            numeric = pd.to_numeric(series, errors="coerce").dropna()
            numeric = numeric[numeric.map(math.isfinite)]
            if not numeric.empty:
                item["numeric_summary"] = {
                    "min": float(numeric.min()),
                    "median": float(numeric.median()),
                    "mean": float(numeric.mean()),
                    "max": float(numeric.max()),
                    "negative_count": int((numeric < 0).sum()),
                }
            if any(token in normalized_name for token in ("sales", "revenue", "amount", "quantity", "units", "profit", "margin")):
                target_candidates.append(str(name))
        elif any(token in normalized_name for token in ("date", "time", "day", "period")):
            non_null = series.dropna()
            parsed = pd.to_datetime(non_null.head(500), errors="coerce", format="mixed", utc=True)
            if len(parsed) and float(parsed.notna().mean()) >= 0.8:
                item["date_parse_rate_sample"] = round(float(parsed.notna().mean()), 3)
                full_dates = pd.to_datetime(non_null, errors="coerce", format="mixed", utc=True).dropna()
                if not full_dates.empty:
                    item["date_min"] = full_dates.min().isoformat()
                    item["date_max"] = full_dates.max().isoformat()
                date_candidates.append(str(name))
        if series.nunique(dropna=True) <= max(200, int(len(frame) * 0.1)) and not pd.api.types.is_numeric_dtype(series):
            dimension_candidates.append(str(name))
        columns.append(item)
    return {
        "row_count": int(len(frame)),
        "column_count": int(len(frame.columns)),
        "duplicate_rows": int(frame.duplicated().sum()),
        "candidate_date_columns": date_candidates,
        "candidate_target_columns": target_candidates,
        "candidate_dimension_columns": dimension_candidates,
        "columns": columns,
    }


@app.post("/api/v1/datasets/{dataset_id}/imports/{import_id}/profile", tags=["profiling"])
def profile_import(
    dataset_id: str,
    import_id: str,
    db: Session = Depends(get_db),
    organization: Organization = Depends(get_current_organization),
) -> dict:
    dataset = _owned_dataset(dataset_id, organization, db)
    record = db.scalar(select(DataImport).where(DataImport.id == import_id, DataImport.dataset_id == dataset.id))
    if record is None:
        raise HTTPException(status_code=404, detail="Import not found")
    try:
        with storage.local_copy(record.stored_path) as source:
            frame = pd.read_csv(source) if source.suffix.lower() == ".csv" else pd.read_parquet(source)
        profile = _profile_frame(frame)
    except Exception as exc:
        record.status = "profile_failed"
        record.error = str(exc)[:2000]
        db.commit()
        raise HTTPException(status_code=422, detail=f"Could not read or profile file: {record.error}") from exc
    record.profile = profile
    record.status = "profiled"
    dataset = db.get(Dataset, dataset_id)
    if dataset is not None and dataset.status == "awaiting_upload":
        dataset.status = "profiled"
    db.commit()
    return {"import_id": record.id, "status": record.status, "profile": profile}


@app.post("/api/v1/datasets/{dataset_id}/imports/{import_id}/profile/jobs", status_code=202, tags=["jobs"])
def queue_profile_import(
    dataset_id: str,
    import_id: str,
    db: Session = Depends(get_db),
    organization: Organization = Depends(get_current_organization),
) -> dict:
    dataset = _owned_dataset(dataset_id, organization, db)
    record = db.scalar(select(DataImport).where(DataImport.id == import_id, DataImport.dataset_id == dataset.id))
    if record is None:
        raise HTTPException(status_code=404, detail="Import not found")
    return _enqueue_job(db, organization, dataset, record, "profile")


@app.patch("/api/v1/datasets/{dataset_id}/mapping", response_model=DatasetRead, tags=["datasets"])
def update_mapping(
    dataset_id: str,
    payload: MappingUpdate,
    db: Session = Depends(get_db),
    organization: Organization = Depends(get_current_organization),
) -> Dataset:
    dataset = _owned_dataset(dataset_id, organization, db)
    latest = db.scalar(select(DataImport).where(DataImport.dataset_id == dataset_id).order_by(DataImport.created_at.desc()))
    if latest is None or latest.profile is None:
        raise HTTPException(status_code=409, detail="Profile an import before configuring its sales columns")
    available = {col["name"] for col in latest.profile["columns"]}
    requested = [payload.date_column, payload.target_column, *payload.series_columns, *payload.dimension_columns]
    missing = sorted(set(requested) - available)
    if missing:
        raise HTTPException(status_code=422, detail={"unknown_columns": missing})
    new_mapping = payload.model_dump()
    mapping_changed = bool(
        dataset.column_mapping
        and _mapping_signature(dataset.column_mapping) != _mapping_signature(new_mapping)
    )
    if mapping_changed:
        imports = db.scalars(select(DataImport).where(DataImport.dataset_id == dataset.id, DataImport.status == "ingested")).all()
        for record in imports:
            record.status = "stale"
        versions = db.scalars(select(ModelVersion).where(ModelVersion.dataset_id == dataset.id, ModelVersion.status != "archived")).all()
        for version in versions:
            version.status = "archived"
    dataset.column_mapping = new_mapping
    if mapping_changed or dataset.status in {"awaiting_upload", "profiled"}:
        dataset.status = "configured"
    db.commit()
    db.refresh(dataset)
    return dataset


@app.post("/api/v1/datasets/{dataset_id}/imports/{import_id}/ingest", tags=["ingestion"])
def ingest_dataset_import(
    dataset_id: str,
    import_id: str,
    db: Session = Depends(get_db),
    organization: Organization = Depends(get_current_organization),
) -> dict:
    dataset = _owned_dataset(dataset_id, organization, db)
    if not dataset.column_mapping:
        raise HTTPException(status_code=409, detail="Configure the dataset mapping before ingestion")
    record = db.scalar(select(DataImport).where(DataImport.id == import_id, DataImport.dataset_id == dataset.id))
    if record is None or record.profile is None:
        raise HTTPException(status_code=404, detail="Profiled import not found")
    try:
        result = ingest_import(db, record, dataset_id, dataset.column_mapping)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Import failed: {record.error or str(exc)[:500]}") from exc
    dataset.status = "ready" if result["status"] == "ingested" else dataset.status
    db.commit()
    return {"import_id": import_id, "dataset_id": dataset_id, **result}


@app.post("/api/v1/datasets/{dataset_id}/imports/{import_id}/ingest/jobs", status_code=202, tags=["jobs"])
def queue_ingest_import(
    dataset_id: str,
    import_id: str,
    db: Session = Depends(get_db),
    organization: Organization = Depends(get_current_organization),
) -> dict:
    dataset = _owned_dataset(dataset_id, organization, db)
    if not dataset.column_mapping:
        raise HTTPException(status_code=409, detail="Configure the dataset mapping before ingestion")
    record = db.scalar(select(DataImport).where(DataImport.id == import_id, DataImport.dataset_id == dataset.id))
    if record is None or record.profile is None:
        raise HTTPException(status_code=404, detail="Profiled import not found")
    return _enqueue_job(db, organization, dataset, record, "ingest")


@app.get("/api/v1/datasets/{dataset_id}/imports", tags=["ingestion"])
def list_imports(
    dataset_id: str,
    db: Session = Depends(get_db),
    organization: Organization = Depends(get_current_organization),
) -> list[dict]:
    _owned_dataset(dataset_id, organization, db)
    imports = db.scalars(select(DataImport).where(DataImport.dataset_id == dataset_id).order_by(DataImport.created_at.desc())).all()
    return [
        {"id": row.id, "filename": row.original_filename, "status": row.status, "sha256": row.sha256,
         "byte_size": row.byte_size, "created_at": row.created_at, "profile": row.profile, "error": row.error,
         "rows_loaded": row.rows_loaded, "rows_rejected": row.rows_rejected,
         "period_start": row.period_start, "period_end": row.period_end}
        for row in imports
    ]


def _select_import(dataset: Dataset, import_id: str | None, db: Session) -> DataImport:
    if not dataset.column_mapping:
        raise HTTPException(status_code=409, detail="Configure the dataset mapping before forecasting")
    record = db.get(DataImport, import_id) if import_id else db.scalar(
        select(DataImport).where(DataImport.dataset_id == dataset.id, DataImport.status == "ingested")
        .order_by(DataImport.created_at.desc())
    )
    if record is None or record.dataset_id != dataset.id or record.status != "ingested":
        raise HTTPException(status_code=404, detail="An ingested import was not found; profile, map and ingest it first")
    if record.mapping_signature != _mapping_signature(dataset.column_mapping):
        raise HTTPException(status_code=409, detail="Dataset mapping changed after ingestion; ingest the file again")
    return record


def _load_series(record: DataImport, db: Session) -> list[dict]:
    observations = db.scalars(
        select(SalesObservation).where(SalesObservation.import_id == record.id)
        .order_by(SalesObservation.series_key, SalesObservation.event_date)
    ).all()
    if not observations:
        raise HTTPException(status_code=409, detail="Import has no normalized sales observations")
    series: dict[str, dict] = {}
    for observation in observations:
        item = series.setdefault(observation.series_key, {"series_key": observation.series_key, "dates": [], "values": [], "dimensions": observation.dimensions})
        item["dates"].append(observation.event_date)
        item["values"].append(float(observation.target_value))
    return list(series.values())


def _seasonal_naive(values: list[float], horizon: int, season: int) -> list[float]:
    if not values:
        raise ValueError("A series is empty")
    season = min(max(1, season), len(values))
    return [float(values[-season + (i % season)]) for i in range(horizon)]


def _metric_summary(actual: list[float], predicted: list[float]) -> dict:
    actual_s, predicted_s = pd.Series(actual, dtype="float64"), pd.Series(predicted, dtype="float64")
    errors = actual_s - predicted_s
    denominator = float(actual_s.abs().sum())
    return {
        "mae": float(errors.abs().mean()),
        "rmse": float((errors.pow(2).mean()) ** 0.5),
        "wape": float(errors.abs().sum() / denominator) if denominator else None,
        "absolute_error_sum": float(errors.abs().sum()),
        "squared_error_sum": float(errors.pow(2).sum()),
        "absolute_actual_sum": denominator,
        "observations": int(len(actual_s)),
    }


@app.post("/api/v1/datasets/{dataset_id}/forecast", tags=["forecasting"])
def forecast_dataset(
    dataset_id: str,
    payload: ForecastRequest,
    db: Session = Depends(get_db),
    organization: Organization = Depends(get_current_organization),
) -> dict:
    dataset = _owned_dataset(dataset_id, organization, db)
    record = _select_import(dataset, payload.import_id, db)
    mapping = dataset.column_mapping
    series = _load_series(record, db)
    model_version = None
    if payload.model_version_id:
        model_version = db.scalar(select(ModelVersion).where(
            ModelVersion.id == payload.model_version_id, ModelVersion.dataset_id == dataset.id
        ))
        if model_version is None:
            raise HTTPException(status_code=404, detail="Model version not found")
    else:
        model_version = db.scalar(select(ModelVersion).where(
            ModelVersion.dataset_id == dataset.id, ModelVersion.status == "production"
        ).order_by(ModelVersion.version.desc()))
    if model_version and model_version.status not in {"candidate", "production"}:
        raise HTTPException(status_code=409, detail="Archived model versions cannot be used for new forecasts")
    try:
        if model_version and not storage.exists(model_version.artifact_path):
            raise HTTPException(status_code=409, detail="Model artifact is missing; retrain the model before forecasting")
        if model_version:
            with storage.local_copy(model_version.artifact_path) as artifact:
                model = load_artifact(artifact)
        else:
            model = None
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=409, detail="Model artifact could not be loaded; retrain the model before forecasting") from exc
    if model_version and model_version.feature_spec.get("mapping_signature") != _mapping_signature(mapping):
        raise HTTPException(status_code=409, detail="Dataset mapping changed after this model was trained; train a new version")
    frequency = mapping["frequency"]
    season = SEASON_LENGTH[frequency]
    outputs = []
    model_series_count = 0
    baseline_fallback_series_count = 0
    for item in series:
        values = item["values"]
        if model and len(values) >= 2 * season:
            try:
                predicted = recursive_forecast(model, values, item["dates"][-1], frequency, payload.horizon)
                model_series_count += 1
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=f"Could not forecast series {item['series_key']}: {exc}") from exc
        else:
            if model:
                baseline_fallback_series_count += 1
            values_predicted = _seasonal_naive(values, payload.horizon, season)
            period = pd.Period(item["dates"][-1], freq=frequency)
            predicted = []
            for step, value in enumerate(values_predicted, 1):
                predicted.append({"date": (period + step).start_time.date().isoformat(), "prediction": value})
        outputs.extend({**item["dimensions"], "series_key": item["series_key"], **forecast} for forecast in predicted)

    algorithm = model_version.algorithm if model_version else "seasonal_naive"
    if model and baseline_fallback_series_count:
        algorithm = f"{algorithm}+seasonal_naive"
    method = "repeat_last_season"
    if model_series_count and baseline_fallback_series_count:
        method = "recursive_ml_with_short_series_baseline"
    elif model_series_count:
        method = "recursive_ml"
    run = ForecastRun(
        dataset_id=dataset_id,
        import_id=record.id,
        model_version_id=model_version.id if model_version else None,
        algorithm=algorithm,
        horizon=payload.horizon,
        metrics={"method": method, "season_length": season, "series_count": len(series),
                 "model_series_count": model_series_count,
                 "baseline_fallback_series_count": baseline_fallback_series_count},
        forecasts=outputs,
    )
    db.add(run)
    db.commit()
    return {"run_id": run.id, "dataset_id": dataset_id, "import_id": record.id,
            "model_version_id": run.model_version_id, "algorithm": run.algorithm,
            "horizon": payload.horizon, "metrics": run.metrics, "forecasts": outputs}


@app.post("/api/v1/datasets/{dataset_id}/backtest", tags=["forecasting"])
def backtest_dataset(
    dataset_id: str,
    payload: BacktestRequest,
    db: Session = Depends(get_db),
    organization: Organization = Depends(get_current_organization),
) -> dict:
    dataset = _owned_dataset(dataset_id, organization, db)
    record = _select_import(dataset, payload.import_id, db)
    series = _load_series(record, db)
    frequency = dataset.column_mapping["frequency"]
    season = SEASON_LENGTH[frequency]
    scores = []
    scored_origins = set()
    for item in series:
        values = item["values"]
        if len(values) < season + payload.horizon:
            continue
        cutoffs = min(payload.windows, max(1, (len(values) - season) // payload.horizon))
        for window in range(cutoffs):
            end = len(values) - payload.horizon * (cutoffs - window)
            if end < season:
                continue
            actual = values[end:end + payload.horizon]
            predicted = _seasonal_naive(values[:end], len(actual), season)
            scores.append(_metric_summary(actual, predicted))
            scored_origins.add(item["dates"][end])
    if not scores:
        raise HTTPException(status_code=422, detail="Not enough history for the selected horizon and seasonal baseline")
    aggregate_actual_count = sum(item["observations"] for item in scores)
    aggregate_absolute_error = sum(item["absolute_error_sum"] for item in scores)
    aggregate_squared_error = sum(item["squared_error_sum"] for item in scores)
    aggregate_absolute_actual = sum(item["absolute_actual_sum"] for item in scores)
    result = {
        "algorithm": "seasonal_naive",
        "horizon": payload.horizon,
        "windows_requested": payload.windows,
        "windows_scored": len(scored_origins),
        "series_windows_scored": len(scores),
        "mean_mae": aggregate_absolute_error / aggregate_actual_count,
        "mean_rmse": (aggregate_squared_error / aggregate_actual_count) ** 0.5,
        "mean_wape": aggregate_absolute_error / aggregate_absolute_actual if aggregate_absolute_actual else None,
        "observations_scored": aggregate_actual_count,
        "note": "Baseline only; compare model candidates on the same rolling cutoffs before promotion.",
    }
    return {"dataset_id": dataset_id, "import_id": record.id, "backtest": result}


@app.post("/api/v1/datasets/{dataset_id}/models/train", status_code=201, tags=["models"])
def train_dataset_model(
    dataset_id: str,
    payload: TrainingRequest,
    db: Session = Depends(get_db),
    organization: Organization = Depends(get_current_organization),
) -> dict:
    dataset = _owned_dataset(dataset_id, organization, db)
    record = _select_import(dataset, payload.import_id, db)
    series = _load_series(record, db)
    try:
        model, metrics, feature_spec = train_global_model(
            series,
            dataset.column_mapping["frequency"],
            payload.validation_fraction,
            _mapping_signature(dataset.column_mapping),
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    current_version = db.scalar(select(ModelVersion.version).where(ModelVersion.dataset_id == dataset.id).order_by(ModelVersion.version.desc()).limit(1))
    next_version = (current_version or 0) + 1
    artifact_path = settings.artifact_dir / dataset.id / f"model-v{next_version}.joblib"
    save_artifact(model, artifact_path)
    try:
        artifact_reference = storage.put_file(
            artifact_path,
            f"{organization.id}/{dataset.id}/models/model-v{next_version}.joblib",
            "application/octet-stream",
        )
        if storage.is_remote(artifact_reference):
            artifact_path.unlink(missing_ok=True)
    except storage.StorageError as exc:
        artifact_path.unlink(missing_ok=True)
        raise HTTPException(status_code=502, detail="Could not store the trained model securely") from exc
    baseline_mae = metrics["seasonal_naive_baseline"]["mae"]
    metrics["beats_seasonal_naive_on_validation_mae"] = metrics["validation"]["mae"] <= baseline_mae
    version = ModelVersion(
        dataset_id=dataset.id,
        import_id=record.id,
        version=next_version,
        algorithm="hist_gradient_boosting",
        artifact_path=artifact_reference,
        feature_spec=feature_spec,
        metrics=metrics,
        status="candidate",
    )
    db.add(version)
    db.commit()
    return {"id": version.id, "dataset_id": dataset.id, "import_id": record.id, "version": version.version,
            "algorithm": version.algorithm, "status": version.status, "metrics": version.metrics,
            "feature_spec": version.feature_spec}


@app.post("/api/v1/datasets/{dataset_id}/models/train/jobs", status_code=202, tags=["jobs"])
def queue_train_model(
    dataset_id: str,
    payload: TrainingRequest,
    db: Session = Depends(get_db),
    organization: Organization = Depends(get_current_organization),
) -> dict:
    dataset = _owned_dataset(dataset_id, organization, db)
    record = _select_import(dataset, None, db)
    return _enqueue_job(
        db, organization, dataset, record, "train",
        {"validation_fraction": payload.validation_fraction},
    )


@app.get("/api/v1/datasets/{dataset_id}/models", tags=["models"])
def list_model_versions(
    dataset_id: str,
    db: Session = Depends(get_db),
    organization: Organization = Depends(get_current_organization),
) -> list[dict]:
    dataset = _owned_dataset(dataset_id, organization, db)
    versions = db.scalars(select(ModelVersion).where(ModelVersion.dataset_id == dataset.id).order_by(ModelVersion.version.desc())).all()
    return [{"id": model.id, "version": model.version, "algorithm": model.algorithm, "status": model.status,
             "import_id": model.import_id, "metrics": model.metrics, "feature_spec": model.feature_spec,
             "created_at": model.created_at} for model in versions]


@app.post("/api/v1/datasets/{dataset_id}/models/{model_version_id}/promote", tags=["models"])
def promote_model_version(
    dataset_id: str,
    model_version_id: str,
    db: Session = Depends(get_db),
    organization: Organization = Depends(get_current_organization),
) -> dict:
    dataset = _owned_dataset(dataset_id, organization, db)
    version = db.scalar(select(ModelVersion).where(ModelVersion.id == model_version_id, ModelVersion.dataset_id == dataset.id))
    if version is None:
        raise HTTPException(status_code=404, detail="Model version not found")
    if version.status != "candidate":
        raise HTTPException(status_code=409, detail="Only a candidate model version can be promoted")
    if not storage.exists(version.artifact_path):
        raise HTTPException(status_code=409, detail="Model artifact is missing; retrain the candidate before promotion")
    if version.feature_spec.get("mapping_signature") != _mapping_signature(dataset.column_mapping or {}):
        raise HTTPException(status_code=409, detail="Dataset mapping changed after this model was trained; train a new version")
    production_versions = db.scalars(select(ModelVersion).where(
        ModelVersion.dataset_id == dataset.id, ModelVersion.status == "production"
    )).all()
    for existing in production_versions:
        existing.status = "archived"
    version.status = "production"
    db.commit()
    return {"model_version_id": version.id, "status": version.status}


@app.get("/api/v1/datasets/{dataset_id}/forecasts", tags=["forecasting"])
def list_forecasts(
    dataset_id: str,
    db: Session = Depends(get_db),
    organization: Organization = Depends(get_current_organization),
) -> list[dict]:
    _owned_dataset(dataset_id, organization, db)
    runs = db.scalars(
        select(ForecastRun).where(ForecastRun.dataset_id == dataset_id).order_by(ForecastRun.created_at.desc())
    ).all()
    return [
        {"id": run.id, "import_id": run.import_id, "model_version_id": run.model_version_id,
         "algorithm": run.algorithm, "horizon": run.horizon,
         "metrics": run.metrics, "forecasts": run.forecasts, "created_at": run.created_at}
        for run in runs
    ]


frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
if frontend_dir.is_dir():
    app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="site")
