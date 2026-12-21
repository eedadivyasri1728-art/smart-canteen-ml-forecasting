# ML Specification — SmartCanteen

Two lightweight ML features, deliberately simple, explainable, and runnable on a laptop.

| # | Feature | Type | Output |
|---|---|---|---|
| M1 | Meal popularity prediction | Regression | Predicted quantity per meal for a target date |
| M2 | Rush-avoidance slot recommendation | Statistical / regression | Expected load ratio per slot; recommended slots |

---

## M1 — Meal Popularity Prediction

### Problem
Predict `quantity_sold` for each `(date, meal)`; rank meals to mark the top 3 as **Popular** and suggest portions to prepare.

### Data (from `demand_history`)
One row per meal per day. Minimum 14 days of data to train; otherwise fallback.

### Features

| Feature | Type | Description |
|---|---|---|
| `meal_id` | categorical (one-hot) | Which meal |
| `category` | categorical | lunch, snack, … |
| `day_of_week` | categorical (one-hot) | 0–6 |
| `is_exam_week` | binary | Higher footfall/snacks |
| `is_holiday` | binary | Near-zero demand |
| `price` | numeric | Price sensitivity |
| `is_veg` | binary | |
| `lag_1` | numeric | Quantity sold same meal yesterday |
| `lag_7` | numeric | Same meal same weekday last week |
| `rolling_mean_7` | numeric | 7-day mean (shifted by 1 to avoid leakage) |
| `rolling_mean_28` | numeric | Longer-term level |

**Target:** `quantity_sold` (non-negative integer; predictions clipped to ≥ 0).

### Models

| Model | Role |
|---|---|
| Baseline: 7-day moving average per meal | Benchmark and runtime fallback |
| **Ridge Regression** | Primary, explainable (coefficients viewable) |
| RandomForestRegressor (100 trees, depth ≤ 8) | Challenger; captures non-linearity |

Select the model with the lowest **MAE on the time-based validation set**. Brief says "basic ML regression", so Ridge is acceptable alone.

### Training Procedure
1. Load `demand_history` joined with `meals`.
2. Sort by date; build lag/rolling features per meal (shift to prevent leakage).
3. Drop rows with null lags (first 28 days).
4. **Time-based split:** last 20% of dates = test (no random shuffle).
5. Pipeline: `ColumnTransformer(OneHotEncoder + StandardScaler)` → regressor.
6. Evaluate MAE, RMSE, R² on test; compare against baseline MAE.
7. Persist best pipeline with `joblib` to `app/ml/artifacts/model.joblib`; write `metrics.json`; insert `model_runs` row.

### Inference
`predict_demand(target_date)`:
1. Build one feature row per active meal. Lags use the latest actuals; for multi-day-ahead dates, use the last available value or the previous prediction.
2. `model.predict` → clip ≥ 0 → round.
3. Store in `predictions`.
4. **Suggested portions** = `ceil(predicted × 1.10)` (10% safety buffer; configurable).
5. **Popular** = top 3 by predicted quantity (excluding meals with predicted < 10).

### Evaluation Targets

| Metric | Target |
|---|---|
| MAE | < 15% of mean daily quantity per meal |
| Beats baseline | MAE ≥ 10% lower than moving average |
| R² | > 0.6 on synthetic data |

### Skeleton (`app/ml/train.py`)

```python
import pandas as pd, numpy as np, joblib
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

CAT = ["meal_id", "category", "day_of_week"]
NUM = ["is_exam_week", "is_holiday", "price", "is_veg",
       "lag_1", "lag_7", "rolling_mean_7", "rolling_mean_28"]

def build_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.sort_values(["meal_id", "date"]).copy()
    g = df.groupby("meal_id")["quantity_sold"]
    df["lag_1"] = g.shift(1)
    df["lag_7"] = g.shift(7)
    df["rolling_mean_7"] = g.shift(1).rolling(7).mean().reset_index(0, drop=True)
    df["rolling_mean_28"] = g.shift(1).rolling(28).mean().reset_index(0, drop=True)
    return df.dropna()

def train(df):
    df = build_features(df)
    cutoff = df["date"].quantile(0.8)
    tr, te = df[df.date <= cutoff], df[df.date > cutoff]
    pre = ColumnTransformer([("c", OneHotEncoder(handle_unknown="ignore"), CAT),
                             ("n", StandardScaler(), NUM)])
    candidates = {"ridge": Ridge(alpha=1.0),
                  "rf": RandomForestRegressor(n_estimators=100, max_depth=8, random_state=42)}
    best = None
    for name, reg in candidates.items():
        pipe = Pipeline([("pre", pre), ("reg", reg)]).fit(tr[CAT+NUM], tr.quantity_sold)
        pred = np.clip(pipe.predict(te[CAT+NUM]), 0, None)
        mae = mean_absolute_error(te.quantity_sold, pred)
        if best is None or mae < best["mae"]:
            best = dict(name=name, pipe=pipe, mae=mae,
                        rmse=mean_squared_error(te.quantity_sold, pred) ** 0.5,
                        r2=r2_score(te.quantity_sold, pred))
    joblib.dump(best["pipe"], "app/ml/artifacts/model.joblib")
    return best
```

---

## M2 — Rush-Avoidance Slot Recommendation

### Problem
Help students choose a slot with a short queue.

### Method (v1: statistical, explainable)
For target date `D` with weekday `w`:
```
expected_load(slot) = mean(slot_load_history.reservations_count
                           where day_of_week = w, last 8 weeks)
                      (optionally weighted: recent weeks × 1.5)
expected_ratio = max(current_bookings(slot, D), expected_load) / capacity
```
Using `max()` means live bookings override the forecast once they exceed it.

### Ranking
1. Exclude full, inactive, and past slots.
2. Sort ascending by `expected_ratio`.
3. Top 2 flagged `recommended = true`.
4. If student passes `around=HH:MM`, rank by `expected_ratio + 0.05 × |minutes_from_preferred| / 15` so suggestions stay near their preferred time.
5. Reason text: "Typically X% quieter than {their chosen slot} on {weekday}s" where X = relative drop.

### v2 (optional upgrade)
Train a `RandomForestRegressor` on `(day_of_week, slot_index, is_exam_week, is_holiday, total_menu_popularity)` → `reservations_count`. Same API, swap inside `ml_service`.

### Crowd label
See `flow.md` §7 (Low < 0.5, Medium 0.5–0.8, High > 0.8).

---

## Synthetic Data Generator (`app/ml/seed_data.py`)

Produce 90 days × all meals, plus slot loads:

```
base_meal_level[m]          # e.g. biryani 110, samosa 70, tea 150
weekday_factor              # Mon 1.00, Tue 1.02, Wed 1.05, Thu 1.03, Fri 0.90, Sat 0.45, Sun 0.20
exam_week_factor            # 1.15 for snacks/beverages, 0.95 for lunch
holiday_factor              # 0.05
trend                       # +0.1% per day
noise                       # Normal(0, 8%) of level
quantity = round(level × weekday × exam × holiday × (1+trend×t) × (1+noise))

slot_load[s] = capacity × Gaussian peak centred 12:50 (σ ≈ 40 min) × weekday_factor + noise
```
This yields a visible lunch peak (12:30–13:15) and weekly seasonality so the model has real signal.

---

## Fallback Behaviour

| Condition | Behaviour |
|---|---|
| No `model.joblib` | Moving average (7-day) per meal; `mode: "fallback"` |
| < 14 days of data | Same fallback |
| New meal with no history | Category mean |
| Model load error | Log, fallback, health shows `model: fallback` |

## Model Governance
- Every training run recorded in `model_runs`.
- A new model is **activated only if** MAE ≤ current MAE × 1.05 (guard against regressions).
- Retrain cadence: weekly (manual button or scheduled task).
- Explainability: show Ridge top coefficients in admin Forecast screen ("What drives demand").
- Privacy: models use aggregate counts only; no personal data.

## Known Limitations
- Synthetic data ≠ real behaviour; metrics are illustrative until real data accumulates.
- Day-ahead only is reliable; multi-day forecasts degrade.
- No cold-start model for brand-new meals beyond category mean.
