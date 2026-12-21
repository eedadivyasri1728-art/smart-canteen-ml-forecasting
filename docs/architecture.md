# Architecture / TRD — SmartCanteen

## 1. Architecture Overview

A **modular monolith**: one Flask app with blueprints, one SQLite database, an in-process scikit-learn service. Simple to build, demo and deploy; modules are separable later.

```mermaid
flowchart LR
    subgraph Client["Browser (HTML/CSS/JS)"]
        S[Student UI]
        A[Admin Dashboard]
    end
    subgraph Server["Flask App"]
        AUTH[auth blueprint]
        STU[student blueprint]
        ADM[admin blueprint]
        API[REST /api/v1]
        SVC[Service layer]
        ML[ML service<br/>scikit-learn]
    end
    DB[(SQLite)]
    MODEL[(model.joblib)]
    S --> AUTH & STU & API
    A --> AUTH & ADM & API
    AUTH & STU & ADM & API --> SVC
    SVC --> DB
    SVC --> ML
    ML --> MODEL
    ML --> DB
```

## 2. Tech Stack

| Layer | Choice | Reason |
|---|---|---|
| Language | Python 3.11+ | Flask + ML in one language |
| Web framework | Flask 3.x | Lightweight, required by brief |
| ORM | Flask-SQLAlchemy 3 | Portable to PostgreSQL later |
| Migrations | Flask-Migrate (Alembic) | Versioned schema |
| Auth | Flask-Login + Werkzeug password hashing | Session cookie auth |
| Forms/CSRF | Flask-WTF | CSRF protection |
| Database | SQLite (default) / Firebase Firestore (optional alt) | Zero-config; see §9 |
| ML | scikit-learn, pandas, numpy, joblib | Linear/Ridge/RandomForest regression |
| Frontend | Jinja2 templates, HTML5, CSS3, vanilla JS (ES6) | No build step |
| Charts | Chart.js (CDN) | Simple dashboards |
| Testing | pytest, pytest-flask | |
| Lint/format | ruff, black | |
| Server | gunicorn (prod), flask run (dev) | |
| Hosting | Azure App Service (Linux, Python) — or Render | Free/low tier |
| CI/CD | GitHub Actions | Test → deploy |

## 3. Folder Structure

```
smart-canteen/
├── app/
│   ├── __init__.py            # create_app(), extensions init
│   ├── config.py              # Dev/Test/Prod configs
│   ├── extensions.py          # db, login_manager, csrf, migrate
│   ├── models/
│   │   ├── __init__.py
│   │   ├── user.py
│   │   ├── meal.py            # Meal, DailyMenu
│   │   ├── slot.py            # TimeSlot
│   │   ├── reservation.py     # Reservation, ReservationItem
│   │   └── analytics.py       # DemandHistory, Prediction, ModelRun
│   ├── blueprints/
│   │   ├── auth/              # routes.py, forms.py
│   │   ├── student/           # routes.py
│   │   ├── admin/             # routes.py, forms.py
│   │   └── api/               # v1 JSON endpoints
│   ├── services/
│   │   ├── reservation_service.py   # booking transaction logic
│   │   ├── menu_service.py
│   │   ├── analytics_service.py     # aggregation queries
│   │   └── ml_service.py            # train / predict / recommend
│   ├── ml/
│   │   ├── features.py        # feature engineering
│   │   ├── train.py           # CLI + callable
│   │   ├── artifacts/         # model.joblib, metrics.json (gitignored)
│   │   └── seed_data.py       # synthetic history generator
│   ├── templates/
│   │   ├── base.html
│   │   ├── auth/ (login.html, register.html)
│   │   ├── student/ (menu.html, slots.html, confirm.html, my_reservations.html)
│   │   └── admin/ (dashboard.html, meals.html, menu.html, slots.html, reservations.html, model.html)
│   ├── static/
│   │   ├── css/ (tokens.css, base.css, components.css)
│   │   ├── js/ (api.js, student.js, admin.js, charts.js)
│   │   └── img/
│   └── utils/ (decorators.py [role_required], validators.py, codes.py)
├── migrations/
├── tests/
│   ├── conftest.py
│   ├── test_auth.py
│   ├── test_reservations.py
│   ├── test_api.py
│   └── test_ml.py
├── scripts/ (seed.py, train_model.py)
├── docs/                      # these md files
├── .env.example
├── requirements.txt
├── wsgi.py
├── Procfile / startup.sh
└── README.md
```

## 4. Authentication and Authorization

- **Method:** server-side sessions via Flask-Login (HttpOnly, SameSite=Lax, Secure in prod).
- **Passwords:** `werkzeug.security.generate_password_hash` (scrypt/pbkdf2); minimum 8 chars.
- **Roles:** `student`, `admin`. Enforced with a `@role_required("admin")` decorator on routes and blueprints.
- **CSRF:** Flask-WTF `CSRFProtect` for form posts; JSON API calls send `X-CSRFToken` header from a meta tag.
- **Rate limiting:** Flask-Limiter on `/auth/login` (5/min/IP) — stretch.
- **Admin bootstrap:** first admin created through `scripts/seed.py` using env vars; no public admin signup.
- **Session lifetime:** 8 hours; "remember me" off by default.

## 5. API Surface (summary)

Full contract in `api.md`. Groups:

| Prefix | Audience | Purpose |
|---|---|---|
| `/auth/*` | public | register, login, logout (HTML forms) |
| `/api/v1/menu`, `/api/v1/slots` | student | read menu & slots |
| `/api/v1/reservations` | student | create/list/cancel |
| `/api/v1/recommendations/slots` | student | rush-avoidance suggestions |
| `/api/v1/admin/*` | admin | CRUD, analytics, forecast, retrain |

## 6. Core Business Logic

### 6.1 Booking transaction (no overbooking)
1. Begin transaction (`BEGIN IMMEDIATE` on SQLite).
2. Validate: slot is open, not past cutoff, user has no other active reservation in same slot (optional rule).
3. Validate each item: meal on today's `daily_menu`, `portions_remaining >= qty`.
4. Check `slot.capacity - occupancy >= 1`, where occupancy = count of `confirmed`/`collected` reservations for that slot and date (derived, no stored counter; see `schema.md` §2.5).
5. Decrement portions, insert reservation + items, generate pickup code.
6. Commit; on any failure rollback and return a typed error.

### 6.2 Cancellation
Allowed while `now <= slot.start - cancel_cutoff_minutes` (default 30). Restores portions and slot count.

## 7. ML Integration

Details in `ml.md`. Key points:
- `ml_service.predict_demand(date)` → list of `{meal_id, predicted_qty}`; results cached in `predictions` table.
- `ml_service.recommend_slots(date)` → slots ranked by predicted load ratio; top 2 flagged `recommended`.
- Model artifact loaded once at startup (lazy) from `app/ml/artifacts/model.joblib`.
- Retraining triggered by CLI (`python scripts/train_model.py`) or admin button (runs synchronously; small data).
- **Fallback:** if no model file exists, use 7-day moving average per meal and historical mean per slot.

## 8. Non-Functional Requirements

| Area | Requirement |
|---|---|
| Performance | p95 < 500 ms for API reads; booking < 800 ms |
| Concurrency | Support ~200 concurrent users on MVP infra |
| Security | OWASP Top 10 baseline: CSRF, XSS (Jinja autoescape), SQLi (ORM), secure cookies, secrets in env |
| Reliability | Daily SQLite file backup (cron / Azure WebJob) |
| Observability | Python `logging` JSON-ish, request ID, `/healthz` endpoint |
| Accessibility | WCAG 2.1 AA target for contrast and keyboard nav |
| Browser support | Last 2 versions of Chrome, Edge, Safari, Firefox |
| Time zone | Store UTC; display in `Asia/Kolkata` (configurable) |

## 9. Database Choice: SQLite vs Firebase

| Criterion | SQLite (recommended) | Firebase Firestore |
|---|---|---|
| Setup | None | Project + service account |
| Transactions for booking | Strong (ACID, SQL) | Supported but more complex |
| Reporting / aggregates | Easy SQL + pandas | Needs exports |
| Offline/real-time | No | Yes |
| Fit | MVP, ML training from SQL | Stretch: real-time crowd meter |

**Decision:** SQLite for MVP. Data access isolated behind services/models so a PostgreSQL (Azure Database) swap is a config change. Firebase is an optional stretch for a live crowd indicator only.

## 10. Configuration (env vars)

```
FLASK_ENV=development
SECRET_KEY=change-me
DATABASE_URL=sqlite:///instance/canteen.db
CANCEL_CUTOFF_MINUTES=30
TIMEZONE=Asia/Kolkata
ADMIN_EMAIL=admin@example.com
ADMIN_PASSWORD=change-me
MODEL_PATH=app/ml/artifacts/model.joblib
```

## 11. Deployment

| Env | Target | Notes |
|---|---|---|
| Local | `flask run` + SQLite file | `.env` file |
| Staging/Prod | **Azure App Service (Linux, Python 3.11)** | gunicorn startup: `gunicorn -w 2 -b 0.0.0.0:8000 wsgi:app` |
| Storage | App Service persistent `/home` for SQLite file | Or move to Azure Database for PostgreSQL |
| CI/CD | GitHub Actions: lint → pytest → deploy via `azure/webapps-deploy` | |
| Secrets | App Service configuration / Key Vault | Never commit `.env` |
| Domain/TLS | App Service managed cert | HTTPS-only |

**Note:** SQLite on multi-instance scale-out is unsafe; keep a single instance or migrate to PostgreSQL before scaling.

## 12. Key Design Decisions (ADR summary)

| # | Decision | Rationale |
|---|---|---|
| ADR-1 | Modular monolith over microservices | Team size, scope, deployment simplicity |
| ADR-2 | Server-rendered Jinja + light JS | No build tooling; fast to ship |
| ADR-3 | scikit-learn in-process | Small data; avoids infra |
| ADR-4 | Session auth over JWT | Same-origin web app; simpler and safer |
| ADR-5 | Capacity counted in reservations per slot | Matches how people queue, simple to explain |
