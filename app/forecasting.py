from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error


SEASON_LENGTH = {"D": 7, "W": 52, "M": 12, "Q": 4}
FEATURE_NAMES = [
    "lag_1", "lag_season", "lag_2_seasons", "mean_last_season", "mean_previous_season",
    "std_last_season", "day_of_week", "month", "quarter",
]


def make_feature_row(history: list[float], timestamp, season: int) -> list[float]:
    if len(history) < 2 * season:
        raise ValueError(f"At least {2 * season} complete periods are required for this model")
    date = pd.Timestamp(timestamp)
    last_season = np.asarray(history[-season:], dtype=float)
    previous_season = np.asarray(history[-2 * season:-season], dtype=float)
    return [
        float(history[-1]),
        float(history[-season]),
        float(history[-2 * season]),
        float(last_season.mean()),
        float(previous_season.mean()),
        float(last_season.std(ddof=0)),
        float(date.day_of_week),
        float(date.month),
        float(date.quarter),
    ]


def _scores(actual: list[float], predicted: list[float]) -> dict:
    actual_array = np.asarray(actual, dtype=float)
    predicted_array = np.asarray(predicted, dtype=float)
    errors = actual_array - predicted_array
    total = float(np.abs(actual_array).sum())
    return {
        "mae": float(mean_absolute_error(actual_array, predicted_array)),
        "rmse": float(mean_squared_error(actual_array, predicted_array) ** 0.5),
        "wape": float(np.abs(errors).sum() / total) if total else None,
        "observations": int(len(actual_array)),
    }


def train_global_model(
    series: list[dict], frequency: str, validation_fraction: float, mapping_signature: str
) -> tuple[object, dict, dict]:
    season = SEASON_LENGTH[frequency]
    train_x: list[list[float]] = []
    train_y: list[float] = []
    validation_x: list[list[float]] = []
    validation_y: list[float] = []
    baseline_y: list[float] = []
    validation_dates = []
    validation_scales = []
    validation_actuals = []
    all_dates = sorted({date for item in series for date in item["dates"]})
    if len(all_dates) < 2:
        raise ValueError("At least two distinct time periods are required")
    cutoff_date = all_dates[min(len(all_dates) - 1, max(1, int(len(all_dates) * (1 - validation_fraction))))]

    for item in series:
        values = [float(value) for value in item["values"]]
        dates = item["dates"]
        first_feature = 2 * season
        if len(values) < first_feature + 2:
            continue
        for index in range(first_feature, len(values)):
            history = values[:index]
            scale = max(float(np.mean(np.abs(history))), 1.0e-8)
            scaled_history = [value / scale for value in history]
            features = make_feature_row(scaled_history, dates[index], season)
            normalized_target = values[index] / scale
            if dates[index] < cutoff_date:
                train_x.append(features)
                train_y.append(normalized_target)
            else:
                validation_x.append(features)
                validation_y.append(normalized_target)
                baseline_y.append(values[index - season])
                validation_scales.append(scale)
                validation_actuals.append(values[index])
                validation_dates.append(dates[index])

    if len(train_x) < 30 or len(validation_x) < 1:
        raise ValueError("Not enough complete history to train and validate. Add more periods or use a coarser frequency.")

    model = HistGradientBoostingRegressor(
        max_iter=120,
        learning_rate=0.08,
        max_leaf_nodes=15,
        l2_regularization=1.0,
        random_state=42,
    )
    model.fit(np.asarray(train_x), np.asarray(train_y))
    predicted_normalized = model.predict(np.asarray(validation_x)).tolist()
    predicted = [prediction * scale for prediction, scale in zip(predicted_normalized, validation_scales)]
    metrics = {
        "validation": _scores(validation_actuals, predicted),
        "seasonal_naive_baseline": _scores(validation_actuals, baseline_y),
        "train_rows": len(train_y),
        "validation_rows": len(validation_y),
        "validation_start": min(validation_dates).isoformat(),
        "validation_end": max(validation_dates).isoformat(),
        "validation_cutoff": cutoff_date.isoformat(),
    }
    # Evaluate on the held-out period first, then refit the saved candidate on all available history.
    model.fit(np.asarray(train_x + validation_x), np.asarray(train_y + validation_y))
    feature_spec = {"feature_names": FEATURE_NAMES, "frequency": frequency, "season_length": season,
                    "validation_fraction": validation_fraction, "random_state": 42,
                    "scale_normalization": "expanding_mean_absolute_target",
                    "mapping_signature": mapping_signature,
                    "missing_period_policy": "explicitly_resolved_at_ingestion"}
    return model, metrics, feature_spec


def save_artifact(model, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, path)


def load_artifact(path: Path):
    return joblib.load(path)


def recursive_forecast(model, history: list[float], last_date, frequency: str, horizon: int) -> list[dict]:
    season = SEASON_LENGTH[frequency]
    period = pd.Period(last_date, freq=frequency)
    values = list(history)
    results = []
    for _ in range(horizon):
        next_period = period + 1
        scale = max(float(np.mean(np.abs(values))), 1.0e-8)
        normalized_history = [value / scale for value in values]
        features = make_feature_row(normalized_history, next_period.start_time, season)
        prediction = float(model.predict(np.asarray([features]))[0]) * scale
        results.append({"date": next_period.start_time.date().isoformat(), "prediction": prediction})
        values.append(prediction)
        period = next_period
    return results
