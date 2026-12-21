# Implementation Plan — SmartCanteen

Build in thin vertical slices. Each phase ends with something runnable and a **definition of done (DoD)**. Keep each AI-assisted prompt scoped to one phase and reference the relevant doc.

Estimated effort: ~4–5 weeks part-time (solo). Reference docs in brackets.

## Dependency Overview

```mermaid
flowchart LR
    P0[0 Setup] --> P1[1 DB + Models]
    P1 --> P2[2 Auth]
    P2 --> P3[3 Admin CRUD]
    P3 --> P4[4 Student Reservation]
    P1 --> P5[5 Seed + ML]
    P4 --> P6[6 ML Integration]
    P5 --> P6
    P6 --> P7[7 Dashboard]
    P7 --> P8[8 UI Polish]
    P8 --> P9[9 Testing]
    P9 --> P10[10 Deploy + Docs]
```

---

## Phase 0 — Project Setup (0.5 day)
**Reference:** `architecture.md`
- Create repo, virtualenv, `requirements.txt` (Flask, Flask-SQLAlchemy, Flask-Migrate, Flask-Login, Flask-WTF, scikit-learn, pandas, numpy, joblib, pytest, gunicorn, python-dotenv).
- App factory `create_app()`, config classes, `.env.example`, blueprints stubs, `wsgi.py`.
- `/healthz` endpoint; base template.
- **DoD:** `flask run` shows landing page; `/healthz` returns ok; `pytest` runs (0 tests OK).

## Phase 1 — Database and Models (1 day)
**Reference:** `schema.md`
- Implement all models, constraints, indexes; initial Alembic migration.
- `scripts/seed.py`: admin, students, meals, slots, daily menu for next 2 days.
- **DoD:** `flask db upgrade && python scripts/seed.py` creates populated DB; model unit tests for constraints pass.

## Phase 2 — Authentication and Roles (1.5 days)
**Reference:** `architecture.md §4`, `flow.md`, `design.md`
- Register, login, logout; password hashing; Flask-Login; CSRF.
- `@role_required` decorator; redirect by role; 403/404 pages.
- Base layout, nav by role.
- **DoD:** student cannot open `/admin`; wrong password shows generic error; auth tests green.

## Phase 3 — Admin Core CRUD (2 days)
**Reference:** `api.md §3`, `schema.md`
- Meals CRUD (+deactivate), slots CRUD, daily menu planner (manual portions, no forecast yet).
- Admin sidebar layout, tables, forms with validation.
- **DoD:** admin can publish tomorrow's menu and slots; invalid input rejected with messages.

## Phase 4 — Student Reservation Flow (3 days)
**Reference:** `flow.md §3`, `api.md §2`, `uml.md §2.1`
- Menu page with cart (JS), slot picker with capacity, review, confirm.
- `ReservationService.create` with transaction + all validations; cancel with cutoff; pickup code.
- My reservations (upcoming/past); admin reservations list, verify code, mark collected.
- **DoD:** end-to-end booking works; concurrency test (two parallel bookings for last spot → one succeeds); cancel restores stock.

## Phase 5 — Synthetic Data and ML Models (3 days)
**Reference:** `ml.md`
- `seed_data.py` generating 90 days of `demand_history` and `slot_load_history`.
- `features.py`, `train.py`; baseline vs Ridge vs RF; save artifact; insert `model_runs`.
- Notebook or script producing metrics and plots (for report).
- **DoD:** `python scripts/train_model.py` prints MAE/RMSE/R², beats baseline; artifact saved.

## Phase 6 — ML Integration (2 days)
**Reference:** `ml.md`, `api.md §2–3`
- `ml_service.predict_demand`, `recommend_slots`, fallback logic.
- Hook into: menu (Popular badge), slot picker (crowd + Recommended + switch nudge), admin menu planner (predicted + suggested portions).
- Admin retrain endpoint + model runs table.
- **DoD:** badges and recommendations visible in UI; removing model file triggers fallback without errors.

## Phase 7 — Admin Dashboard and Analytics (2 days)
**Reference:** `design.md §6`, `api.md §3`
- KPI tiles, predicted vs actual chart, slot-load heatmap, top meals.
- Forecast page with metrics and Ridge coefficients.
- Nightly aggregation job/CLI to update history tables.
- **DoD:** charts render from real DB data; empty states handled.

## Phase 8 — UI Polish and Accessibility (2 days)
**Reference:** `design.md`, `flow.md §4–5, §8`
- Apply tokens, components, responsive layouts, skeletons, toasts, error pages.
- Accessibility pass (contrast, focus, labels, keyboard path).
- **DoD:** Lighthouse Accessibility ≥ 90 on key pages; works at 360px width.

## Phase 9 — Testing and Hardening (2 days)
**Reference:** `testing.md`
- Unit, integration, API, ML tests; edge cases from `flow.md §5`.
- Security checks: CSRF, authz on every admin route, input validation, secure cookie flags.
- **DoD:** coverage ≥ 80% on services; all P0 acceptance tests pass.

## Phase 10 — Deployment and Documentation (1.5 days)
**Reference:** `architecture.md §11`
- `startup.sh`/gunicorn, GitHub Actions (lint → test → deploy), Azure App Service config, env vars, HTTPS.
- Backup script for SQLite; README with screenshots; export UML diagrams to PNG; short demo video/script.
- **DoD:** public URL works; fresh clone → running in < 10 minutes via README.

---

## Stretch Backlog (post-MVP)
1. Email confirmation / reminders.
2. Microsoft Entra ID (Azure AD) SSO for campus accounts.
3. Firebase Firestore live crowd meter.
4. PostgreSQL migration (Azure Database).
5. Rate limiting and audit log.
6. PWA install + offline menu.
7. QR code for pickup instead of 6-char code.
8. Waste report (predicted vs actual vs leftover).

## Prompt Scoping Tips (for AI-assisted coding)
- One phase per session; paste only the relevant doc sections.
- Always state: "Follow `schema.md` table names exactly" and "Follow `api.md` contracts".
- Ask for tests alongside each service.
- After each phase, run the DoD checks before moving on; commit with message `phase-N: …`.

## Risk Register (build-time)

| Risk | Phase | Mitigation |
|---|---|---|
| Scope creep (payments, notifications) | All | Hold to `prd.md` out-of-scope list |
| Booking race conditions | 4 | Use `BEGIN IMMEDIATE`; write concurrency test early |
| ML looks "too perfect" on synthetic data | 5 | Add noise; report honestly; discuss limitations |
| SQLite on Azure multi-instance | 10 | Pin to 1 instance or migrate to PostgreSQL |
