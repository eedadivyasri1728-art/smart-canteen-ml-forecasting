from datetime import date, timedelta

import numpy as np
from app.models import Meal


def predict_demand(target_date):
    meals = Meal.query.filter_by(is_active=True).all()
    recent = {}
    try:
        from app.extensions import db
        from sqlalchemy import text
        rows = db.session.execute(text("SELECT meal_id, AVG(quantity_sold) AS avg_qty FROM demand_history WHERE date >= :start AND date < :target GROUP BY meal_id"), {"start": (target_date - timedelta(days=7)).isoformat(), "target": target_date.isoformat()}).all()
        recent = {row.meal_id: float(row.avg_qty or 0) for row in rows}
    except Exception:
        pass
    try:
        import joblib
        import pandas as pd
        from app.extensions import db
        from app.ml.train import ARTIFACT, CATEGORICAL, NUMERIC
        from sqlalchemy import text
        if ARTIFACT.exists():
            model = joblib.load(ARTIFACT)
            features = []
            for meal in meals:
                rows = db.session.execute(text("SELECT date, quantity_sold FROM demand_history WHERE meal_id=:meal AND date < :target ORDER BY date DESC LIMIT 28"), {"meal": meal.id, "target": target_date.isoformat()}).all()
                rows = list(reversed(rows))
                values = [row.quantity_sold for row in rows]
                if len(values) >= 28:
                    features.append({"meal_id": meal.id, "category": meal.category, "day_of_week": target_date.weekday(), "is_veg": int(meal.is_veg), "price": float(meal.price), "lag_1": values[-1], "lag_7": values[-7], "rolling_mean_7": sum(values[-7:]) / 7, "rolling_mean_28": sum(values) / 28})
            if features:
                predictions = model.predict(pd.DataFrame(features)[CATEGORICAL + NUMERIC]).clip(min=0)
                by_id = {meal.id: meal.name for meal in meals}
                return sorted([{"meal_id": row["meal_id"], "name": by_id[row["meal_id"]], "predicted_qty": round(float(prediction)), "suggested_portions": int(np.ceil(prediction * 1.1)), "mode": "ml"} for row, prediction in zip(features, predictions)], key=lambda row: row["predicted_qty"], reverse=True)
    except Exception:
        pass
    predictions = []
    for meal in meals:
        forecast = max(0, round(recent.get(meal.id, 35 if meal.category == "lunch" else 20)))
        predictions.append({"meal_id": meal.id, "name": meal.name, "predicted_qty": forecast, "suggested_portions": int(np.ceil(forecast * 1.1)), "mode": "fallback"})
    return sorted(predictions, key=lambda row: row["predicted_qty"], reverse=True)
