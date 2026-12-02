"""Database-backed at-least-once processing for large analytics tasks."""
from datetime import timedelta
import logging
import threading
import time

import pandas as pd
from sqlalchemy import and_, or_, select, text

from app.config import get_settings
from app.database import SessionLocal
from app.models import BackgroundJob, DataImport, Dataset, ModelVersion, utcnow
from app.storage import local_copy, put_file, is_remote

logger = logging.getLogger("foregrid.worker")
settings = get_settings()


def _assume_role(db, role: str) -> None:
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text(f"SET ROLE {role}"))


def _claim_job() -> dict | None:
    db = SessionLocal()
    try:
        _assume_role(db, "foregrid_worker")
        now = utcnow()
        available = and_(BackgroundJob.status == "queued", BackgroundJob.available_at <= now)
        expired = and_(BackgroundJob.status == "running", BackgroundJob.lease_expires_at <= now)
        job = db.scalar(
            select(BackgroundJob)
            .where(or_(available, expired))
            .order_by(BackgroundJob.available_at, BackgroundJob.created_at)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if job is None:
            db.rollback()
            return None
        job.status = "running"
        job.attempts += 1
        job.lease_expires_at = now + timedelta(seconds=settings.worker_lease_seconds)
        job.error = None
        db.commit()
        return {
            "id": job.id,
            "organization_id": job.organization_id,
            "dataset_id": job.dataset_id,
            "import_id": job.import_id,
            "job_type": job.job_type,
            "payload": job.payload or {},
            "attempts": job.attempts,
            "max_attempts": job.max_attempts,
        }
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def _execute_job(claim: dict) -> dict:
    from app import main
    from app.forecasting import save_artifact, train_global_model
    from app.ingestion import ingest_import
    from app.models import ForecastRun

    db = SessionLocal()
    try:
        _assume_role(db, "foregrid_app")
        if db.get_bind().dialect.name == "postgresql":
            db.execute(
                text("SELECT set_config('app.current_organization_id', :organization_id, false)"),
                {"organization_id": claim["organization_id"]},
            )
        dataset = db.get(Dataset, claim["dataset_id"])
        record = db.get(DataImport, claim["import_id"]) if claim["import_id"] else None
        if dataset is None:
            raise ValueError("The dataset was deleted before this job started")
        if claim["job_type"] in {"profile", "ingest", "train"} and record is None:
            raise ValueError("The import was deleted before this job started")

        if claim["job_type"] == "profile":
            with local_copy(record.stored_path) as source:
                frame = pd.read_csv(source) if source.suffix.lower() == ".csv" else pd.read_parquet(source)
            record.profile = main._profile_frame(frame)
            record.status = "profiled"
            if dataset.status == "awaiting_upload":
                dataset.status = "profiled"
            result = {"import_id": record.id, "status": record.status, "profile": record.profile}
        elif claim["job_type"] == "ingest":
            if not dataset.column_mapping:
                raise ValueError("Configure the dataset mapping before ingestion")
            if record.profile is None:
                raise ValueError("Profile the import before ingestion")
            result = ingest_import(db, record, dataset.id, dataset.column_mapping)
            if result["status"] == "ingested":
                dataset.status = "ready"
                db.commit()
            result = {"import_id": record.id, "dataset_id": dataset.id, **result}
        elif claim["job_type"] == "train":
            if not dataset.column_mapping:
                raise ValueError("Configure the dataset mapping before training")
            if record.status != "ingested":
                raise ValueError("Ingest the import before training")
            series = main._load_series(record, db)
            model, metrics, feature_spec = train_global_model(
                series,
                dataset.column_mapping["frequency"],
                float(claim["payload"].get("validation_fraction", 0.2)),
                main._mapping_signature(dataset.column_mapping),
            )
            current_version = db.scalar(
                select(ModelVersion.version)
                .where(ModelVersion.dataset_id == dataset.id)
                .order_by(ModelVersion.version.desc()).limit(1)
            )
            next_version = (current_version or 0) + 1
            artifact = settings.artifact_dir / dataset.id / f"model-v{next_version}.joblib"
            save_artifact(model, artifact)
            try:
                artifact_ref = put_file(
                    artifact,
                    f"{claim['organization_id']}/{dataset.id}/models/model-v{next_version}.joblib",
                    "application/octet-stream",
                )
                if is_remote(artifact_ref):
                    artifact.unlink(missing_ok=True)
            except Exception:
                artifact.unlink(missing_ok=True)
                raise
            baseline_mae = metrics["seasonal_naive_baseline"]["mae"]
            metrics["beats_seasonal_naive_on_validation_mae"] = metrics["validation"]["mae"] <= baseline_mae
            version = ModelVersion(
                dataset_id=dataset.id, import_id=record.id, version=next_version,
                algorithm=feature_spec["algorithm"], artifact_path=artifact_ref,
                feature_spec=feature_spec, metrics=metrics, status="candidate",
            )
            db.add(version)
            db.commit()
            result = {"id": version.id, "dataset_id": dataset.id, "import_id": record.id,
                      "version": version.version, "algorithm": version.algorithm,
                      "status": version.status, "metrics": version.metrics,
                      "feature_spec": version.feature_spec}
        else:
            raise ValueError("Unsupported job type")

        if claim["job_type"] == "profile":
            db.commit()
        return result
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def _finish_job(claim: dict, result: dict | None = None, error: str | None = None) -> None:
    db = SessionLocal()
    try:
        _assume_role(db, "foregrid_worker")
        job = db.get(BackgroundJob, claim["id"])
        if job is None:
            return
        job.lease_expires_at = None
        job.updated_at = utcnow()
        if error is None:
            job.status = "succeeded"
            job.result = result
            job.error = None
        elif job.attempts < job.max_attempts:
            job.status = "queued"
            job.result = None
            job.error = error[:2000]
            delay = min(300, 5 * (2 ** max(0, job.attempts - 1)))
            job.available_at = utcnow() + timedelta(seconds=delay)
        else:
            job.status = "failed"
            job.error = error[:2000]
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def run_once() -> bool:
    claim = _claim_job()
    if claim is None:
        return False
    try:
        result = _execute_job(claim)
    except Exception as exc:
        message = str(exc)[:2000] or exc.__class__.__name__
        logger.exception("Background job failed", extra={"job_id": claim["id"], "job_type": claim["job_type"]})
        _finish_job(claim, error=message)
    else:
        _finish_job(claim, result=result)
    return True


def start_worker() -> threading.Event:
    stop_event = threading.Event()

    def loop() -> None:
        while not stop_event.is_set():
            try:
                did_work = run_once()
            except Exception:
                logger.exception("Background worker iteration failed")
                did_work = False
            if not did_work:
                stop_event.wait(settings.worker_poll_seconds)

    threading.Thread(target=loop, name="foregrid-worker", daemon=True).start()
    return stop_event
