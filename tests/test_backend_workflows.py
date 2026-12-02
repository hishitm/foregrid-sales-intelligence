import csv
import hashlib
import io
import math
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from fastapi import HTTPException, UploadFile
from pydantic import ValidationError
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import Session, sessionmaker

from app import main, worker
from app.database import Base
from app.ingestion import ingest_import, normalize_import
from app.models import (
    BackgroundJob,
    DataImport,
    Dataset,
    ForecastRun,
    ModelVersion,
    Organization,
    SalesObservation,
)
from app.schemas import (
    BacktestRequest,
    DatasetCreate,
    ForecastRequest,
    MappingUpdate,
    OrganizationCreate,
    TrainingRequest,
)


class BackendWorkflowTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory(prefix="foregrid-test-")
        self.root = Path(self.temp_dir.name)
        self.engine = create_engine(
            f"sqlite:///{self.root / 'test.db'}",
            connect_args={"check_same_thread": False},
        )

        @event.listens_for(self.engine, "connect")
        def enable_foreign_keys(connection, _record) -> None:
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine, expire_on_commit=False)
        self.previous_settings = (
            main.settings.upload_dir,
            main.settings.artifact_dir,
            main.settings.max_upload_mb,
        )
        main.settings.upload_dir = self.root / "uploads"
        main.settings.artifact_dir = self.root / "artifacts"
        main.settings.max_upload_mb = 100
        self.org_payload = main.create_organization(
            OrganizationCreate(name="Audit Company", slug="audit-company"), self.db
        )
        self.organization = self.db.get(Organization, self.org_payload["id"])
        self.dataset = main.create_dataset(
            DatasetCreate(name="Sales history"), self.db, self.organization
        )

    def tearDown(self) -> None:
        self.db.close()
        self.engine.dispose()
        (
            main.settings.upload_dir,
            main.settings.artifact_dir,
            main.settings.max_upload_mb,
        ) = self.previous_settings
        self.temp_dir.cleanup()

    def test_company_sales_to_forecast_workflow(self) -> None:
        rows = [["date", "sales", "product", "region"]]
        for offset in range(60):
            day = (date(2025, 1, 1) + timedelta(days=offset)).isoformat()
            amount = 20 + offset * 0.4 + math.sin(offset * 2 * math.pi / 7) * 3
            rows.append([day, round(amount, 2), "long", "east"])
        for offset in range(5):
            day = (date(2025, 1, 1) + timedelta(days=offset)).isoformat()
            rows.append([day, 7 + offset, "short", "west"])
        csv_buffer = io.StringIO()
        csv.writer(csv_buffer).writerows(rows)

        uploaded = main.upload_dataset_file(
            self.dataset.id,
            UploadFile(file=io.BytesIO(csv_buffer.getvalue().encode()), filename="sales.csv"),
            self.db,
            self.organization,
        )
        record = self.db.get(DataImport, uploaded["import_id"])
        self.assertTrue(Path(record.stored_path).is_file())
        self.assertEqual(record.sha256, uploaded["sha256"])

        profile = main.profile_import(self.dataset.id, record.id, self.db, self.organization)
        self.assertEqual(profile["profile"]["row_count"], 65)
        main.update_mapping(
            self.dataset.id,
            MappingUpdate(
                date_column="date",
                target_column="sales",
                series_columns=["product"],
                dimension_columns=["region"],
                frequency="D",
                timezone="UTC",
                missing_period_policy="error",
            ),
            self.db,
            self.organization,
        )
        ingested = main.ingest_dataset_import(self.dataset.id, record.id, self.db, self.organization)
        self.assertEqual(ingested["rows_loaded"], 65)

        baseline = main.forecast_dataset(
            self.dataset.id, ForecastRequest(horizon=7), self.db, self.organization
        )
        self.assertEqual(len(baseline["forecasts"]), 14)
        self.assertEqual(baseline["algorithm"], "seasonal_naive")

        backtest = main.backtest_dataset(
            self.dataset.id,
            BacktestRequest(horizon=7, windows=2),
            self.db,
            self.organization,
        )["backtest"]
        self.assertEqual(backtest["windows_scored"], 2)
        self.assertEqual(backtest["series_windows_scored"], 2)
        self.assertGreaterEqual(backtest["mean_mae"], 0)

        candidate = main.train_dataset_model(
            self.dataset.id, TrainingRequest(), self.db, self.organization
        )
        main.promote_model_version(self.dataset.id, candidate["id"], self.db, self.organization)
        learned = main.forecast_dataset(
            self.dataset.id, ForecastRequest(horizon=7), self.db, self.organization
        )
        self.assertEqual(len(learned["forecasts"]), 14)
        self.assertEqual(learned["metrics"]["model_series_count"], 1)
        self.assertEqual(learned["metrics"]["baseline_fallback_series_count"], 1)
        self.assertIn("seasonal_naive", learned["algorithm"])

        # Tenant boundaries and cascading deletion must hold at the database layer.
        other = main.create_organization(
            OrganizationCreate(name="Other Company", slug="other-company"), self.db
        )
        other_org = self.db.get(Organization, other["id"])
        with self.assertRaises(HTTPException) as caught:
            main._owned_dataset(self.dataset.id, other_org, self.db)
        self.assertEqual(caught.exception.status_code, 404)
        stored_path = Path(record.stored_path)
        main.delete_organization(self.db, self.organization)
        self.db.expire_all()
        for model in (Dataset, DataImport, SalesObservation, ModelVersion, ForecastRun):
            self.assertEqual(self.db.scalar(select(func.count()).select_from(model)), 0)
        self.assertFalse(stored_path.exists())
        main.delete_organization(self.db, other_org)

    def test_timezone_dimensions_and_missing_period_policies(self) -> None:
        source = self.root / "edge.csv"
        mapping = {
            "date_column": "date",
            "target_column": "sales",
            "series_columns": [],
            "dimension_columns": ["region"],
            "frequency": "D",
            "timezone": "UTC",
            "missing_period_policy": "error",
            "dataset_id": "dataset",
            "import_id": "import",
        }
        source.write_text(
            "date,sales,region\n2025-01-01,10,east\n2025-01-02,11,east\n",
            encoding="utf-8",
        )
        result = normalize_import(source, mapping)
        self.assertEqual(len(result[0]), 2)
        self.assertEqual(result[0][0]["dimensions"]["region"], "east")

        source.write_text(
            "date,sales,region\n2025-01-01,10,east\n2025-01-01,20,west\n",
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "series_columns"):
            normalize_import(source, mapping)

        source.write_text(
            "date,sales\n2025-01-01T10:00:00-05:00,10\n"
            "2025-01-02T10:00:00+01:00,11\n2025-01-03 10:00:00,12\n",
            encoding="utf-8",
        )
        mixed = normalize_import(source, {**mapping, "dimension_columns": [], "timezone": "America/New_York"})
        self.assertEqual(len(mixed[0]), 3)

        source.write_text("date,sales\n2025-01-01,10\n2025-01-03,12\n", encoding="utf-8")
        gap_mapping = {**mapping, "dimension_columns": []}
        with self.assertRaisesRegex(ValueError, "missing periods"):
            normalize_import(source, gap_mapping)
        filled = normalize_import(source, {**gap_mapping, "missing_period_policy": "zero"})
        self.assertEqual([float(row["target_value"]) for row in filled[0]], [10.0, 0.0, 12.0])

        with self.assertRaises(ValidationError):
            MappingUpdate(date_column="date", target_column="date")

    def test_failed_reingestion_keeps_last_successful_observations(self) -> None:
        source = self.root / "retry.csv"
        mapping = {
            "date_column": "date",
            "target_column": "sales",
            "series_columns": [],
            "dimension_columns": [],
            "frequency": "D",
            "timezone": "UTC",
            "missing_period_policy": "error",
        }
        source.write_text(
            "date,sales\n2025-01-01,10\n2025-01-02,11\n2025-01-03,12\n",
            encoding="utf-8",
        )
        record = DataImport(
            dataset_id=self.dataset.id,
            original_filename=source.name,
            stored_path=str(source),
            sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
            byte_size=source.stat().st_size,
            status="profiled",
        )
        self.db.add(record)
        self.db.commit()
        ingest_import(self.db, record, self.dataset.id, mapping)

        source.write_text("date,sales\n2025-01-01,10\n2025-01-03,12\n", encoding="utf-8")
        record.status = "stale"
        self.db.commit()
        with self.assertRaisesRegex(ValueError, "missing periods"):
            ingest_import(self.db, record, self.dataset.id, mapping)
        count = self.db.scalar(
            select(func.count()).select_from(SalesObservation).where(SalesObservation.import_id == record.id)
        )
        self.assertEqual(count, 3)
        self.assertEqual(self.db.get(DataImport, record.id).status, "ingest_failed")

    def test_upload_rejects_empty_and_oversized_files(self) -> None:
        with self.assertRaises(HTTPException) as empty:
            main.upload_dataset_file(
                self.dataset.id,
                UploadFile(file=io.BytesIO(b""), filename="empty.csv"),
                self.db,
                self.organization,
            )
        self.assertEqual(empty.exception.status_code, 422)

        main.settings.max_upload_mb = 0
        try:
            with self.assertRaises(HTTPException) as oversized:
                main.upload_dataset_file(
                    self.dataset.id,
                    UploadFile(file=io.BytesIO(b"x"), filename="large.csv"),
                    self.db,
                    self.organization,
                )
            self.assertEqual(oversized.exception.status_code, 413)
        finally:
            main.settings.max_upload_mb = 100
        self.assertEqual(list(main.settings.upload_dir.glob("*.csv")) if main.settings.upload_dir.exists() else [], [])

    def test_durable_worker_profiles_a_queued_import(self) -> None:
        upload = UploadFile(
            file=io.BytesIO(b"date,sales\n2025-01-01,10\n2025-01-02,12\n"),
            filename="worker-sales.csv",
        )
        imported = main.upload_dataset_file(self.dataset.id, upload, self.db, self.organization)
        job = BackgroundJob(
            organization_id=self.organization.id,
            dataset_id=self.dataset.id,
            import_id=imported["import_id"],
            job_type="profile",
            payload={},
        )
        self.db.add(job)
        self.db.commit()
        job_id = job.id

        original_factory = worker.SessionLocal
        worker.SessionLocal = sessionmaker(bind=self.engine, autoflush=False, expire_on_commit=False)
        try:
            self.assertTrue(worker.run_once())
            refreshed = self.db.get(BackgroundJob, job_id)
            imported_row = self.db.get(DataImport, imported["import_id"])
            self.db.refresh(refreshed)
            self.db.refresh(imported_row)
            self.assertEqual(refreshed.status, "succeeded", refreshed.error)
            self.assertEqual(refreshed.result["status"], "profiled")
            self.assertEqual(imported_row.profile["row_count"], 2)
        finally:
            worker.SessionLocal = original_factory


if __name__ == "__main__":
    unittest.main()
