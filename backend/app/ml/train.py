"""Train a time-aware meal demand model from demand_history."""
from pathlib import Path

import joblib
import json
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from app.extensions import db
from app.models import DemandHistory, Meal, ModelRun

ARTIFACT = Path(__file__).parent / "artifacts" / "model.joblib"
CATEGORICAL = ["meal_id", "category", "day_of_week"]
NUMERIC = ["is_veg", "price", "lag_1", "lag_7", "rolling_mean_7", "rolling_mean_28"]


def build_features(frame):
    frame = frame.sort_values(["meal_id", "date"]).copy()
    grouped = frame.groupby("meal_id")["quantity_sold"]
    frame["lag_1"] = grouped.shift(1)
    frame["lag_7"] = grouped.shift(7)
    frame["rolling_mean_7"] = grouped.transform(lambda values: values.shift(1).rolling(7).mean())
    frame["rolling_mean_28"] = grouped.transform(lambda values: values.shift(1).rolling(28).mean())
    return frame.dropna()


def train():
    frame = training_frame()
    if frame.empty:
        raise ValueError("No demand history is available. Seed the demo data first.")
    frame["date"] = pd.to_datetime(frame["date"])
    features = build_features(frame)
    if len(features) < 20:
        raise ValueError("At least 20 feature rows are required to train the model.")
    dates = sorted(features.date.unique())
    cutoff = dates[max(1, int(len(dates) * 0.8)) - 1]
    training, validation = features[features.date <= cutoff], features[features.date > cutoff]
    if validation.empty:
        raise ValueError("Not enough unique dates for a time-based validation split.")
    preprocessor = ColumnTransformer([("category", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL), ("number", StandardScaler(), NUMERIC)])
    pipeline = Pipeline([("features", preprocessor), ("regressor", Ridge(alpha=1.0))])
    pipeline.fit(training[CATEGORICAL + NUMERIC], training.quantity_sold)
    predicted = pipeline.predict(validation[CATEGORICAL + NUMERIC]).clip(min=0)
    metrics = {"mae": float(mean_absolute_error(validation.quantity_sold, predicted)), "rmse": float(mean_squared_error(validation.quantity_sold, predicted) ** 0.5), "r2": float(r2_score(validation.quantity_sold, predicted)), "train_rows": int(len(training))}
    # Keep the chronological holdout score, then refit on all history for serving.
    pipeline.fit(features[CATEGORICAL + NUMERIC], features.quantity_sold)
    ARTIFACT.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, ARTIFACT)
    (ARTIFACT.parent / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    db.session.add(ModelRun(model_type="ridge", mae=metrics["mae"], rmse=metrics["rmse"], r2=metrics["r2"], train_rows=len(training), artifact_path=str(ARTIFACT)))
    db.session.commit()
    return metrics


def training_frame():
    rows = []
    meals = Meal.query.filter_by(is_active=True).all()
    for meal in meals:
        for row in DemandHistory.query.filter_by(meal_id=meal.id).order_by(DemandHistory.date).all():
            rows.append({"date": row.date, "meal_id": meal.id, "quantity_sold": row.quantity_sold, "day_of_week": row.date.weekday(), "category": meal.category, "price": float(meal.price), "is_veg": int(meal.is_veg)})
    return pd.DataFrame(rows)
