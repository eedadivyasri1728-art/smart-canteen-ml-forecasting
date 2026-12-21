# API Specification — SmartCanteen (v1)

Base path: `/api/v1`. JSON in/out. Auth: session cookie (login via `/auth/login`). Mutating requests require header `X-CSRFToken`. Dates are ISO `YYYY-MM-DD`; times `HH:MM`.

## Conventions

**Success:** `200/201` with `{ "data": ... }`.
**Error:** `{ "error": { "code": "SLOT_FULL", "message": "Slot just filled up." } }`.

| HTTP | Meaning |
|---|---|
| 400 | Validation error |
| 401 | Not authenticated |
| 403 | Wrong role / not owner |
| 404 | Not found |
| 409 | Conflict (slot full, out of stock, duplicate) |
| 422 | Business-rule violation (past cutoff, past date) |
| 500 | Unexpected error |

**Error codes:** `VALIDATION_ERROR`, `UNAUTHENTICATED`, `FORBIDDEN`, `NOT_FOUND`, `SLOT_FULL`, `SLOT_CLOSED`, `OUT_OF_STOCK`, `DUPLICATE_RESERVATION`, `PAST_CUTOFF`, `INVALID_DATE`, `MODEL_UNAVAILABLE`.

---

## 1. Auth (HTML form routes)

| Method | Path | Body | Result |
|---|---|---|---|
| POST | `/auth/register` | name, email, password, confirm | 302 → login |
| POST | `/auth/login` | email, password | 302 → `/menu` or `/admin` |
| POST | `/auth/logout` | — | 302 → `/` |
| GET | `/api/v1/me` | — | Current user `{id,name,email,role}` |

## 2. Student endpoints

### GET `/menu?date=2026-12-17`
Returns the day's menu with popularity.
```json
{ "data": {
  "date": "2026-12-17",
  "items": [
    { "meal_id": 3, "name": "Veg Biryani", "category": "lunch", "price": 70.0,
      "is_veg": true, "portions_remaining": 42, "is_popular": true,
      "predicted_qty": 118.4 }
  ]}}
```
`predicted_qty` is omitted for students; `is_popular` = top-3 predicted meals.

### GET `/slots?date=2026-12-17`
```json
{ "data": [
  { "slot_id": 5, "start": "12:30", "end": "12:45", "capacity": 40,
    "booked": 36, "remaining": 4, "load_ratio": 0.9, "crowd": "high",
    "recommended": false },
  { "slot_id": 9, "start": "13:30", "end": "13:45", "capacity": 40,
    "booked": 8, "remaining": 32, "load_ratio": 0.2, "crowd": "low",
    "recommended": true }
]}
```

### GET `/recommendations/slots?date=2026-12-17&around=12:30`
Ranked suggestions (top 3), optionally nearest to a preferred time.
```json
{ "data": [
  { "slot_id": 9, "start": "13:30", "expected_load_ratio": 0.22,
    "reason": "Typically 55% quieter than 12:30 on Thursdays" }
]}
```

### POST `/reservations`
```json
{ "slot_id": 9, "date": "2026-12-17",
  "items": [ { "meal_id": 3, "quantity": 1 }, { "meal_id": 7, "quantity": 2 } ] }
```
`201` →
```json
{ "data": { "id": 311, "status": "confirmed", "pickup_code": "K7M2QX",
  "slot": {"start":"13:30","end":"13:45"}, "date":"2026-12-17",
  "total": 150.0, "items": [ ... ] } }
```
Errors: 409 `SLOT_FULL` / `OUT_OF_STOCK` / `DUPLICATE_RESERVATION`, 422 `PAST_CUTOFF` / `INVALID_DATE`, 400 `VALIDATION_ERROR`.

### GET `/reservations?status=upcoming|past`
List of the caller's reservations (newest first).

### GET `/reservations/<id>`
Owner or admin only.

### POST `/reservations/<id>/cancel`
Owner (before cutoff) or admin. `200 { "data": {"status":"cancelled"} }`; 422 `PAST_CUTOFF`.

## 3. Admin endpoints (`role=admin`)

### Meals
| Method | Path | Notes |
|---|---|---|
| GET | `/admin/meals` | All meals incl. inactive |
| POST | `/admin/meals` | `{name, category, price, is_veg, description}` |
| PUT | `/admin/meals/<id>` | Partial update |
| POST | `/admin/meals/<id>/deactivate` | Soft delete |

### Daily menu
| Method | Path | Notes |
|---|---|---|
| GET | `/admin/menu?date=` | Includes `predicted_qty` and `suggested_portions` |
| PUT | `/admin/menu?date=` | `{items:[{meal_id, portions_total}]}`; rejects total < booked |

### Slots
| Method | Path |
|---|---|
| GET | `/admin/slots` |
| POST | `/admin/slots` `{start,end,capacity}` |
| PUT | `/admin/slots/<id>` |
| POST | `/admin/slots/<id>/deactivate` |

### Reservations
| Method | Path | Notes |
|---|---|---|
| GET | `/admin/reservations?date=&slot_id=&status=&q=` | `q` matches pickup code or student |
| POST | `/admin/reservations/verify` | `{pickup_code, date}` → reservation details |
| POST | `/admin/reservations/<id>/collect` | Sets `collected` |

### Analytics and ML
| Method | Path | Response |
|---|---|---|
| GET | `/admin/analytics/summary?date=` | KPIs: reservations, peak slot, utilisation, popular meals |
| GET | `/admin/analytics/slot-load?days=30` | Heatmap matrix weekday × slot |
| GET | `/admin/analytics/demand?meal_id=&days=30` | Actual vs predicted series |
| GET | `/admin/forecast?date=` | Per-meal `predicted_qty`, `suggested_portions`, `model_run_id` |
| POST | `/admin/model/retrain` | Trains, stores run → `{mae, rmse, r2, train_rows}` |
| GET | `/admin/model/runs` | Training history |

Example `GET /admin/forecast?date=2026-12-17`:
```json
{ "data": { "model_run_id": 4, "mode": "ml",
  "items": [ { "meal_id": 3, "name": "Veg Biryani",
               "predicted_qty": 118.4, "suggested_portions": 130 } ] } }
```
`mode` is `"ml"` or `"fallback"`.

## 4. Utility
| Method | Path | Notes |
|---|---|---|
| GET | `/healthz` | `{status:"ok", db:"ok", model:"loaded|fallback"}` — public |

## 5. Rate Limits (stretch)
- `/auth/login`: 5/min/IP
- `POST /reservations`: 10/min/user
