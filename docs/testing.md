# Test Plan — SmartCanteen

Tools: `pytest`, `pytest-flask`, `pytest-cov`, Flask test client, in-memory SQLite (`sqlite:///:memory:`).

## 1. Test Pyramid

| Level | Scope | Target |
|---|---|---|
| Unit | Models, validators, code generator, feature engineering, ML helpers | Fast, many |
| Service/Integration | ReservationService, MenuService, MLService with test DB | Core logic |
| API/Functional | HTTP endpoints, auth, roles | Every endpoint |
| Manual / UAT | Full flows on a phone-sized viewport | Release gate |

Coverage target: ≥ 80% on `services/` and `ml/`.

## 2. Acceptance Tests (P0)

| ID | Scenario | Expected |
|---|---|---|
| AT-01 | Register with valid data | Account created; redirect to login |
| AT-02 | Register with duplicate email | Error shown; no new row |
| AT-03 | Login valid / invalid | Success redirect by role / generic error |
| AT-04 | Student opens `/admin` | 403 |
| AT-05 | Anonymous opens `/menu` | Redirect to login |
| AT-06 | View menu for today | Items with stock, Popular badge on top-3 |
| AT-07 | Reserve valid items in free slot | 201, pickup code, stock −qty |
| AT-08 | Reserve more than remaining stock | 409 `OUT_OF_STOCK`, no changes |
| AT-09 | Reserve in full slot | 409 `SLOT_FULL` |
| AT-10 | Two concurrent bookings for last spot | Exactly one succeeds |
| AT-11 | Cancel before cutoff | `cancelled`, stock restored |
| AT-12 | Cancel after cutoff | 422 `PAST_CUTOFF` |
| AT-13 | Student cancels another's reservation | 403 |
| AT-14 | Admin creates meal, publishes menu | Visible to students |
| AT-15 | Admin lowers portions below booked | Rejected with validation message |
| AT-16 | Admin verifies code and collects | Status `collected`; second collect rejected |
| AT-17 | Slot recommendations | Lowest-load slots flagged `recommended` |
| AT-18 | Retrain model | New `model_runs` row; metrics returned |
| AT-19 | Remove model file | App serves fallback predictions; `/healthz` shows `fallback` |
| AT-20 | Reserve for past date | 422 `INVALID_DATE` |

## 3. Unit/Service Test Examples

```python
def test_booking_decrements_stock(db, student, slot, menu_item):
    res = ReservationService.create(student, slot.id, date.today(),
                                    [{"meal_id": menu_item.meal_id, "quantity": 2}])
    assert res.status == "confirmed"
    assert DailyMenu.query.get(menu_item.id).portions_remaining == menu_item.portions_total - 2

def test_slot_full_rejected(db, student, slot_full):
    with pytest.raises(SlotFullError):
        ReservationService.create(student, slot_full.id, date.today(), items)

def test_cancel_restores_stock(...): ...
def test_pickup_code_charset_and_uniqueness(): ...
```

### Concurrency test
Use `threading` with two app contexts against a file-based SQLite DB; assert `Reservation.count == 1` and one thread receives `SlotFullError`.

## 4. ML Tests

| Test | Assertion |
|---|---|
| Feature builder has no leakage | `lag_1` for day *t* equals quantity at *t−1*; rolling uses `shift(1)` |
| Time-based split | max(train.date) < min(test.date) |
| Predictions non-negative | `all(pred >= 0)` |
| Model beats baseline | `mae_model <= 0.9 * mae_baseline` on seeded data (fixed random seed) |
| Artifact round-trip | save → load → same predictions |
| Fallback | Missing artifact returns moving-average values with `mode == "fallback"` |
| Slot recommender | On crafted history, quietest slot ranks first; full slots excluded |
| Governance | New model with MAE > 1.05× current is not activated |

## 5. Security Tests

| Check | Method |
|---|---|
| Every `/admin*` and `/api/v1/admin*` route rejects student & anonymous | Parametrised test over URL map |
| CSRF enforced on POST/PUT | Request without token → 400 |
| Passwords stored hashed | Inspect DB value ≠ plaintext |
| SQL injection strings in search/query params | No error, no leakage (ORM) |
| XSS payload in meal name | Rendered escaped |
| Session cookie flags in prod config | `HttpOnly`, `Secure`, `SameSite=Lax` |
| Login throttling (if enabled) | 6th attempt in a minute → 429 |

## 6. Non-Functional Checks

| Area | Method | Pass |
|---|---|---|
| Performance | Locust/ab: 100 users on `/api/v1/slots` | p95 < 500 ms |
| Booking load | 50 parallel bookings | No overbooking; p95 < 800 ms |
| Accessibility | Lighthouse + axe on menu, slots, confirm, dashboard | Score ≥ 90, no critical axe issues |
| Responsive | 360px, 768px, 1280px manual | No horizontal scroll, tap targets ≥ 44px |
| Browser | Chrome, Edge, Safari, Firefox latest | Core flow works |

## 7. Manual UAT Script (10 minutes)
1. Register as student → login.
2. Browse today's menu; note Popular badges.
3. Add 2 meals; open slots; pick a **High** slot → accept nudge to a recommended slot.
4. Confirm; note pickup code.
5. Open My reservations; cancel; verify stock increased (as admin).
6. As admin: add a meal, plan tomorrow's menu using suggested portions, publish.
7. As student: rebook; as admin: verify code and mark collected.
8. Admin: open Forecast, click Retrain, compare metrics.
9. Delete `model.joblib`, reload Forecast → "Fallback mode" shown.

## 8. CI Pipeline (GitHub Actions)

```
on: [push, pull_request]
jobs:
  test:
    steps: checkout → setup-python 3.11 → pip install -r requirements.txt
           → ruff check . → black --check . → pytest --cov=app --cov-fail-under=80
  deploy (main only, after test):
    azure/webapps-deploy
```

## 9. Defect Severity

| Sev | Definition | Fix SLA (project) |
|---|---|---|
| S1 | Data loss, overbooking, auth bypass | Block release |
| S2 | Core flow broken | Before release |
| S3 | Minor UI/UX issue | Backlog |
