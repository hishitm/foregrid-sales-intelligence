from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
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


def _make_scaled_feature_row(values, index: int, timestamp, season: int, scale: float) -> list[float]:
    """Build normalized lag features from only the two seasonal windows needed."""
    tail = np.asarray(values[index - 2 * season:index], dtype=float)
    if len(tail) < 2 * season:
        raise ValueError(f"At least {2 * season} complete periods are required for this model")
    date = pd.Timestamp(timestamp)
    last_season = tail[season:]
    previous_season = tail[:season]
    return [
        float(tail[-1] / scale),
        float(tail[-season] / scale),
        float(tail[-2 * season] / scale),
        float(last_season.mean() / scale),
        float(previous_season.mean() / scale),
        float(last_season.std(ddof=0) / scale),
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
    sample_dates = []
    feature_rows = []
    targets = []
    scales = []
    actuals = []
    baselines = []

    for item in series:
        values = np.asarray(item["values"], dtype=float)
        dates = item["dates"]
        first_feature = 2 * season
        if len(values) < first_feature + 2:
            continue
        cumulative_absolute = np.cumsum(np.abs(values))
        for index in range(first_feature, len(values)):
            scale = max(float(cumulative_absolute[index - 1] / index), 1.0e-8)
            features = _make_scaled_feature_row(values, index, dates[index], season, scale)
            normalized_target = values[index] / scale
            sample_dates.append(dates[index])
            feature_rows.append(features)
            targets.append(normalized_target)
            scales.append(scale)
            actuals.append(values[index])
            baselines.append(values[index - season])

    feature_matrix = np.asarray(feature_rows, dtype=float)
    target_array = np.asarray(targets, dtype=float)
    scale_array = np.asarray(scales, dtype=float)
    actual_array = np.asarray(actuals, dtype=float)
    baseline_array = np.asarray(baselines, dtype=float)
    sample_times = pd.to_datetime(sample_dates).to_numpy()
    cutoff_time = np.datetime64(pd.Timestamp(cutoff_date))
    train_mask = sample_times < cutoff_time
    validation_mask = ~train_mask
    train_x, train_y = feature_matrix[train_mask], target_array[train_mask]
    validation_x, validation_y = feature_matrix[validation_mask], target_array[validation_mask]
    validation_scales = scale_array[validation_mask]
    validation_actuals = actual_array[validation_mask]
    baseline_y = baseline_array[validation_mask]
    validation_dates = [sample_dates[index] for index in np.flatnonzero(validation_mask)]

    if len(train_x) < 30 or len(validation_x) < 1:
        raise ValueError("Not enough complete history to train and validate. Add more periods or use a coarser frequency.")

    candidates = {
        "hist_gradient_boosting": lambda: HistGradientBoostingRegressor(
            max_iter=120,
            learning_rate=0.08,
            max_leaf_nodes=15,
            l2_regularization=1.0,
            random_state=42,
        ),
        "random_forest": lambda: RandomForestRegressor(
            n_estimators=160,
            max_depth=6,
            min_samples_leaf=5,
            max_features=0.85,
            n_jobs=1,
            random_state=42,
        ),
        "ridge": lambda: Ridge(alpha=10.0),
    }
    candidate_scores = {}
    for name, candidate_factory in candidates.items():
        candidate = candidate_factory()
        candidate.fit(np.asarray(train_x), np.asarray(train_y))
        normalized = candidate.predict(np.asarray(validation_x)).tolist()
        predicted = [prediction * scale for prediction, scale in zip(normalized, validation_scales)]
        candidate_scores[name] = _scores(validation_actuals, predicted)

    def selection_score(score: dict) -> float:
        return score["wape"] if score["wape"] is not None else score["mae"]

    model_selection_scores = {}
    fold_count = 0
    cutoff_index = all_dates.index(cutoff_date)
    first_fold_index = max(2 * season + 30, int(cutoff_index * 0.4))
    if cutoff_index - first_fold_index >= max(3 * season, 12):
        fold_edges = np.linspace(first_fold_index, cutoff_index, 5, dtype=int)
        fold_actuals = {name: [] for name in candidates}
        fold_predictions = {name: [] for name in candidates}
        for fold_start, fold_end in zip(fold_edges[:-1], fold_edges[1:]):
            fold_start_time = np.datetime64(pd.Timestamp(all_dates[fold_start]))
            fold_end_time = np.datetime64(pd.Timestamp(all_dates[fold_end]))
            fold_train_mask = sample_times < fold_start_time
            fold_validation_mask = (sample_times >= fold_start_time) & (sample_times < fold_end_time)
            if int(fold_train_mask.sum()) < 30 or not fold_validation_mask.any():
                continue
            fold_x, fold_y = feature_matrix[fold_train_mask], target_array[fold_train_mask]
            for name, candidate_factory in candidates.items():
                candidate = candidate_factory().fit(fold_x, fold_y)
                normalized = candidate.predict(feature_matrix[fold_validation_mask])
                fold_predictions[name].extend(
                    (normalized * scale_array[fold_validation_mask]).tolist()
                )
                fold_actuals[name].extend(actual_array[fold_validation_mask].tolist())
            fold_count += 1
        if fold_count:
            model_selection_scores = {
                name: _scores(fold_actuals[name], fold_predictions[name])
                for name in candidates
            }

    selection_scores = model_selection_scores or candidate_scores
    selected_name = min(selection_scores, key=lambda name: selection_score(selection_scores[name]))
    model = candidates[selected_name]()
    metrics = {
        "validation": candidate_scores[selected_name],
        "candidate_validation": candidate_scores,
        "model_selection": {
            "method": "walk_forward_wape" if model_selection_scores else "holdout_wape",
            "folds": fold_count,
            "scores": selection_scores,
        },
        "seasonal_naive_baseline": _scores(validation_actuals, baseline_y),
        "train_rows": len(train_y),
        "validation_rows": len(validation_y),
        "validation_start": min(validation_dates).isoformat(),
        "validation_end": max(validation_dates).isoformat(),
        "validation_cutoff": cutoff_date.isoformat(),
    }
    # Evaluate on the held-out period first, then refit the saved candidate on all available history.
    model.fit(feature_matrix, target_array)
    feature_spec = {"feature_names": FEATURE_NAMES, "frequency": frequency, "season_length": season,
                    "validation_fraction": validation_fraction, "random_state": 42,
                    "algorithm": selected_name,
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
    absolute_sum = float(np.abs(values).sum())
    results = []
    for _ in range(horizon):
        next_period = period + 1
        scale = max(absolute_sum / len(values), 1.0e-8)
        features = _make_scaled_feature_row(values, len(values), next_period.start_time, season, scale)
        prediction = float(model.predict(np.asarray([features]))[0]) * scale
        results.append({"date": next_period.start_time.date().isoformat(), "prediction": prediction})
        values.append(prediction)
        absolute_sum += abs(prediction)
        period = next_period
    return results
