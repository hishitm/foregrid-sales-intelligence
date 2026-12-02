import hashlib
import json
import math
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import numpy as np
from sqlalchemy import delete, insert
from sqlalchemy.orm import Session

from app.models import DataImport, SalesObservation
from app.storage import local_copy


def _json_value(value):
    missing = pd.isna(value)
    if isinstance(missing, (bool, np.bool_)) and missing:
        return None
    if hasattr(value, "item"):
        value = value.item()
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def _read_frame(path: Path) -> pd.DataFrame:
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path)
    if path.suffix.lower() == ".parquet":
        return pd.read_parquet(path)
    raise ValueError("Only CSV and Parquet files are supported")


def normalize_import(path: Path, mapping: dict) -> tuple[list[dict], int, int, object, object]:
    frame = _read_frame(path)
    frame.columns = [str(name) for name in frame.columns]
    if frame.columns.duplicated().any():
        raise ValueError("The uploaded file contains duplicate column names; rename them before mapping")
    date_column, target_column = mapping["date_column"], mapping["target_column"]
    series_columns = list(mapping["series_columns"])
    synthetic_series = not series_columns
    dimension_columns = list(dict.fromkeys([*series_columns, *mapping["dimension_columns"]]))
    if date_column not in frame.columns or target_column not in frame.columns:
        raise ValueError("Mapped date or target column is missing from the uploaded file")
    if set(series_columns + dimension_columns).difference(frame.columns):
        raise ValueError("A mapped series or dimension column is missing from the uploaded file")

    source_timezone = mapping["timezone"]
    try:
        parsed_dates = pd.to_datetime(frame[date_column], errors="coerce", format="mixed")
        if parsed_dates.dt.tz is None:
            parsed_dates = parsed_dates.dt.tz_localize(source_timezone, ambiguous="NaT", nonexistent="NaT")
        else:
            parsed_dates = parsed_dates.dt.tz_convert(source_timezone)
    except (AttributeError, ValueError, TypeError):
        # Mixed UTC offsets produce object dtype in pandas. Normalize each value
        # while preserving the configured timezone for naive source timestamps.
        zone = ZoneInfo(source_timezone)
        normalized = []
        for value in frame[date_column].tolist():
            try:
                timestamp = pd.Timestamp(value)
                if pd.isna(timestamp):
                    normalized.append(pd.NaT)
                elif timestamp.tzinfo is None:
                    normalized.append(timestamp.tz_localize(zone, ambiguous="NaT", nonexistent="NaT"))
                else:
                    normalized.append(timestamp.tz_convert(zone))
            except (ValueError, TypeError, OverflowError):
                normalized.append(pd.NaT)
        parsed_dates = pd.Series(pd.DatetimeIndex(normalized), index=frame.index)
    frame[date_column] = parsed_dates.dt.tz_localize(None)
    frame[target_column] = pd.to_numeric(frame[target_column], errors="coerce")
    frame[target_column] = frame[target_column].replace([np.inf, -np.inf], np.nan)
    raw_count = len(frame)
    frame = frame.dropna(subset=[date_column, target_column]).copy()
    rejected = raw_count - len(frame)
    if frame.empty:
        raise ValueError("No rows contain both a valid date and numeric target")

    if not series_columns:
        frame["__single_series__"] = "all"
        series_columns = ["__single_series__"]
    frequency = mapping["frequency"]
    frame["__period__"] = frame[date_column].dt.to_period(frequency)
    keys = [*series_columns, "__period__"]
    # Descriptive dimensions are retained only when they are constant within a
    # series; changing values must be part of the series key to avoid silently
    # combining sales from different products, regions, or channels.
    descriptive_columns = [column for column in dimension_columns if column not in series_columns]
    series_groups = [("all", frame)] if synthetic_series else frame.groupby(series_columns, dropna=False, sort=False)
    for _series_key, series_frame in series_groups:
        changing = [column for column in descriptive_columns if series_frame[column].nunique(dropna=False) > 1]
        if changing:
            names = ", ".join(changing)
            raise ValueError(f"Dimension column(s) {names} change within a time series. Add them to series_columns to forecast them separately.")
    aggregation = {target_column: "sum", **{column: "first" for column in descriptive_columns}}
    grouped = frame.groupby(keys, dropna=False, as_index=False).agg(aggregation)
    rows: list[dict] = []
    missing_periods = 0

    for key, series_frame in grouped.groupby(series_columns, dropna=False, sort=False):
        key_values = key if isinstance(key, tuple) else (key,)
        normalized_keys = [_json_value(value) for value in key_values]
        series_payload = json.dumps(list(zip(series_columns, normalized_keys)), sort_keys=True, separators=(",", ":"))
        series_key = hashlib.sha256(series_payload.encode("utf-8")).hexdigest()
        amounts = series_frame.set_index("__period__")[target_column].sort_index()
        expected_count = amounts.index.max().ordinal - amounts.index.min().ordinal + 1
        absent_count = expected_count - len(amounts)
        missing_periods += absent_count
        if absent_count and mapping["missing_period_policy"] == "error":
            raise ValueError(
                f"Found {absent_count} missing periods in a series. Choose missing_period_policy='zero' only "
                "when an absent row means zero sales; otherwise repair the source data before ingestion."
            )
        if mapping["missing_period_policy"] == "zero":
            expected = pd.period_range(amounts.index.min(), amounts.index.max(), freq=frequency)
            amounts = amounts.reindex(expected, fill_value=0)

        sample = series_frame.iloc[0]
        dimensions = {column: _json_value(sample[column]) for column in dimension_columns}
        for period, amount in amounts.items():
            rows.append({
                "dataset_id": mapping["dataset_id"],
                "import_id": mapping["import_id"],
                "series_key": series_key,
                "event_date": period.start_time.date(),
                "target_value": Decimal(str(amount)),
                "dimensions": dimensions,
            })

    if not rows:
        raise ValueError("No sales observations were produced from this import")
    timestamps = pd.to_datetime([row["event_date"] for row in rows])
    return rows, rejected, missing_periods, timestamps.min().date(), timestamps.max().date()


def ingest_import(db: Session, record: DataImport, dataset_id: str, mapping: dict) -> dict:
    mapping_signature = hashlib.sha256(json.dumps(mapping, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
    if record.status == "ingested" and record.mapping_signature == mapping_signature:
        return {"status": "ingested", "rows_loaded": record.rows_loaded, "already_ingested": True}
    if record.status == "processing":
        raise ValueError("This import is already being processed")

    record.status = "processing"
    record.error = None
    db.commit()
    try:
        with local_copy(record.stored_path) as source_path:
            rows, rejected, missing_periods, period_start, period_end = normalize_import(
                source_path,
                {**mapping, "dataset_id": dataset_id, "import_id": record.id},
            )
        db.execute(delete(SalesObservation).where(SalesObservation.import_id == record.id))
        for offset in range(0, len(rows), 5000):
            db.execute(insert(SalesObservation), rows[offset:offset + 5000])
        record.rows_loaded = len(rows)
        record.rows_rejected = rejected
        record.mapping_signature = mapping_signature
        record.period_start = period_start
        record.period_end = period_end
        record.status = "ingested"
        db.commit()
        return {"status": record.status, "rows_loaded": record.rows_loaded, "rows_rejected": rejected,
                "missing_periods": missing_periods, "period_start": period_start.isoformat(),
                "period_end": period_end.isoformat()}
    except Exception as exc:
        db.rollback()
        failed_record = db.get(DataImport, record.id)
        if failed_record is not None:
            failed_record.status = "ingest_failed"
            failed_record.error = str(exc)[:2000]
            db.commit()
        raise
