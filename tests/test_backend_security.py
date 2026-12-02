import io
import tempfile
import unittest
from pathlib import Path

from fastapi import HTTPException, UploadFile
from pydantic import ValidationError
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import Session

from app import main
from app.config import Settings
from app.database import Base
from app.models import DataImport, Dataset, Organization
from app.schemas import (
    BacktestRequest,
    DatasetCreate,
    ForecastRequest,
    OrganizationCreate,
    OrganizationRead,
    TrainingRequest,
)


class BackendSecurityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory(prefix="foregrid-security-")
        self.root = Path(self.temp_dir.name)
        self.engine = create_engine(
            f"sqlite:///{self.root / 'security.db'}",
            connect_args={"check_same_thread": False},
        )

        @event.listens_for(self.engine, "connect")
        def enable_foreign_keys(connection, _record) -> None:
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine, expire_on_commit=False)
        self.previous_settings = (main.settings.upload_dir, main.settings.artifact_dir)
        main.settings.upload_dir = self.root / "uploads"
        main.settings.artifact_dir = self.root / "artifacts"
        self.company = main.create_organization(
            OrganizationCreate(name="Primary Company", slug="primary-company"), self.db
        )
        self.organization = self.db.get(Organization, self.company["id"])
        self.dataset = main.create_dataset(
            DatasetCreate(name="Private sales"), self.db, self.organization
        )

    def tearDown(self) -> None:
        self.db.close()
        self.engine.dispose()
        main.settings.upload_dir, main.settings.artifact_dir = self.previous_settings
        self.temp_dir.cleanup()

    def assertHttpStatus(self, expected_status: int, function, *args, **kwargs) -> None:
        with self.assertRaises(HTTPException) as caught:
            function(*args, **kwargs)
        self.assertEqual(caught.exception.status_code, expected_status)

    def test_api_key_is_required_hashed_and_rotation_revokes_old_key(self) -> None:
        raw_key = self.company["api_key"]
        self.assertHttpStatus(401, main.get_current_organization, None, self.db)
        self.assertHttpStatus(401, main.get_current_organization, "invalid-key", self.db)
        self.assertEqual(main.get_current_organization(raw_key, self.db).id, self.organization.id)
        self.assertNotEqual(self.organization.api_key_hash, raw_key)
        self.assertTrue(raw_key.startswith(self.organization.api_key_prefix))

        rotated = main.rotate_api_key(self.db, self.organization)
        self.assertHttpStatus(401, main.get_current_organization, raw_key, self.db)
        self.assertEqual(
            main.get_current_organization(rotated["api_key"], self.db).id,
            self.organization.id,
        )
        public_record = OrganizationRead.model_validate(
            main.organization_me(self.organization)
        ).model_dump()
        self.assertNotIn("api_key", public_record)
        self.assertNotIn("api_key_hash", public_record)

    def test_foreign_company_cannot_read_or_mutate_dataset_resources(self) -> None:
        foreign_data = main.create_organization(
            OrganizationCreate(name="Foreign Company", slug="foreign-company"), self.db
        )
        foreign_org = self.db.get(Organization, foreign_data["id"])
        self.assertEqual(main.list_datasets(self.db, foreign_org), [])

        protected_calls = [
            (main.get_dataset, (self.dataset.id, self.db, foreign_org)),
            (main.delete_dataset, (self.dataset.id, self.db, foreign_org)),
            (main.list_imports, (self.dataset.id, self.db, foreign_org)),
            (main.forecast_dataset, (self.dataset.id, ForecastRequest(horizon=1), self.db, foreign_org)),
            (main.backtest_dataset, (self.dataset.id, BacktestRequest(), self.db, foreign_org)),
            (main.train_dataset_model, (self.dataset.id, TrainingRequest(), self.db, foreign_org)),
            (main.list_model_versions, (self.dataset.id, self.db, foreign_org)),
            (main.list_forecasts, (self.dataset.id, self.db, foreign_org)),
        ]
        for function, args in protected_calls:
            with self.subTest(route=function.__name__):
                self.assertHttpStatus(404, function, *args)
        self.assertIsNotNone(self.db.get(Dataset, self.dataset.id))

    def test_traversal_filename_is_confined_and_cleanup_cannot_escape_root(self) -> None:
        upload = UploadFile(
            file=io.BytesIO(b"date,sales\n2025-01-01,10\n"),
            filename="..\\..\\outside.csv",
        )
        result = main.upload_dataset_file(self.dataset.id, upload, self.db, self.organization)
        stored = Path(self.db.scalar(select(DataImport.stored_path).where(DataImport.id == result["import_id"])))
        self.assertTrue(stored.is_file())
        self.assertEqual(stored.resolve().parent, main.settings.upload_dir.resolve())

        outside = self.root / "outside-sentinel.txt"
        outside.write_text("keep", encoding="utf-8")
        failures = main._remove_files_under_root([str(outside)], main.settings.upload_dir)
        self.assertEqual(failures, 1)
        self.assertEqual(outside.read_text(encoding="utf-8"), "keep")

        main.delete_dataset(self.dataset.id, self.db, self.organization)
        self.assertFalse(stored.exists())
        self.assertTrue(outside.exists())

    def test_duplicate_signup_is_conflict_and_sql_shaped_name_is_data(self) -> None:
        self.assertHttpStatus(
            409,
            main.create_organization,
            OrganizationCreate(name="Duplicate", slug="primary-company"),
            self.db,
        )
        suspicious_name = "Northwind'); DROP TABLE organizations;--"
        created = main.create_organization(
            OrganizationCreate(name=suspicious_name, slug="sql-shaped-input"), self.db
        )
        self.assertEqual(
            self.db.scalar(select(Organization.name).where(Organization.id == created["id"])),
            suspicious_name,
        )
        self.assertIsNotNone(self.db.get(Organization, self.organization.id))

    def test_signup_rate_limit_is_shared_in_database(self) -> None:
        original_limit = main.settings.signup_rate_limit
        main.settings.signup_rate_limit = 1
        try:
            with self.assertRaises(HTTPException) as caught:
                main.create_organization(
                    OrganizationCreate(name="Rate limited", slug="rate-limited"),
                    self.db,
                )
            self.assertEqual(caught.exception.status_code, 429)
            self.assertIn("Retry-After", caught.exception.headers)
            self.assertIsNone(self.db.scalar(select(Organization.id).where(Organization.slug == "rate-limited")))
        finally:
            main.settings.signup_rate_limit = original_limit

    def test_production_settings_fail_closed_on_local_or_insecure_defaults(self) -> None:
        with self.assertRaises(ValidationError):
            Settings(environment="production", database_url="sqlite:///local.db")
        with self.assertRaises(ValidationError):
            Settings(
                environment="production",
                database_url="postgresql+psycopg://sales:secret@localhost:5432/sales",
                rate_limit_secret="x" * 32,
                cors_origins="http://example.com",
            )
        settings = Settings(
            environment="production",
            database_url="postgresql+psycopg://sales:secret@db.example.com:5432/sales?sslmode=require",
            rate_limit_secret="x" * 32,
            cors_origins="https://analytics.example.com",
            storage_backend="supabase",
            supabase_url="https://foregrid.example.supabase.co",
            supabase_service_role_key="server-only-test-secret",
            worker_enabled=True,
        )
        self.assertEqual(settings.environment, "production")


if __name__ == "__main__":
    unittest.main()
