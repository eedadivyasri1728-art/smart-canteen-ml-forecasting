# SmartCanteen

AI-powered campus canteen reservations with a responsive student experience, protected operations console, and an explainable meal-demand forecasting pipeline.

## Architecture

This repository has a separate React frontend and Flask backend. The React app uses HTML, CSS, and JavaScript (JSX) and talks to a versioned JSON API. The Flask backend owns authentication, SQLAlchemy models, reservation and slot services, SQLite persistence, and the machine-learning pipeline.

```text
frontend/
├── src/App.jsx       # React screens and student/admin workflows
├── src/api.js        # API client and CSRF handling
├── src/styles.css    # responsive UI styling
└── index.html        # Vite/React entry point
backend/
├── app/blueprints/   # API and auth routes
├── app/models/       # SQLAlchemy persistence entities
├── app/services/     # reservations, slot capacity, forecasts
├── app/ml/           # feature engineering, training, demo data
└── scripts/          # repeatable data seeding and model training
docs/                 # product, schema, architecture and API specs
```

## Run locally

Python 3.11 or newer is recommended.

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python backend\scripts\seed.py
python backend\scripts\train_model.py
flask --app backend.wsgi run --debug
```

In a second terminal, run the frontend:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. The Vite dev server proxies API calls to Flask on port 5000. The seeded admin credentials come from `ADMIN_EMAIL` and `ADMIN_PASSWORD` in `.env`. The defaults are for local development only; set a unique password and secret before sharing or deploying the app.

## Main routes

- React routes/views: landing, sign-in, registration, menu and booking, orders, and admin screens for meals, daily menu, pickup windows and pickups
- `/api/v1/auth/register`, `/api/v1/auth/login`, `/api/v1/auth/logout` session authentication
- `/api/v1/menu`, `/api/v1/slots`, `/api/v1/recommendations/slots`, `/api/v1/reservations` student API
- `/api/v1/admin/overview`, `/api/v1/admin/forecast`, `/api/v1/admin/meals`, `/api/v1/admin/menu`, `/api/v1/admin/slots`, `/api/v1/admin/reservations` admin API
- `/healthz` database health check

## Machine learning

`python backend/scripts/seed.py` creates 90 days of synthetic demand history for 10 sample meals (900 meal-day rows) and a small menu. The database is the canonical dataset; the same script exports it to `backend/data/demand_history.csv` for inspection and reuse. The current data is generated, not real canteen transaction history. Replace or augment it with anonymized daily meal totals before using the forecasts for kitchen decisions.

`python backend/scripts/train_model.py` engineers lag and rolling features, evaluates a Ridge regression model on the latest 20% of dates, writes the trained artifact to `backend/app/ml/artifacts/model.joblib`, records metrics in `metrics.json` and `model_runs`, then refits on all available history. Demand predictions use that saved model when enough history is available and otherwise use the recent average/category fallback. The synthetic holdout metrics demonstrate the pipeline only; they do not predict real-world accuracy.

### Optional text-generation guide

The student menu has an **Ask the canteen guide** action. It sends only the selected date’s public menu, prices, remaining portions, and aggregate pickup-slot load to Groq. It does not send account details or reservations. With no key or if the provider is unavailable, the backend returns a deterministic local suggestion instead.

1. Create a Groq account and API key in the [Groq Console](https://console.groq.com/keys).
2. Add the Groq key to the root `.env` file as `GROQ_API_KEY=...`. Keep it server-side; never put it in a `VITE_` variable or frontend code.
3. The default `GROQ_MODEL=openai/gpt-oss-20b` uses Groq's current GPT-OSS 20B model. Change it only to a model ID available to your Groq account.
4. Restart Flask and use **Ask the canteen guide** from the student menu.

Groq uses an OpenAI-compatible chat completions endpoint. Free-plan quotas depend on the model and account, and can change; check your [Groq rate limits](https://console.groq.com/docs/rate-limits) and [supported model IDs](https://console.groq.com/docs/models). Provider data policies should be reviewed before sending sensitive data; this integration only sends menu and aggregate capacity facts.

## Engineering notes

- Passwords use Werkzeug's adaptive password hashing; user registration only creates student accounts.
- Mutating browser forms use Flask-WTF CSRF tokens. JSON mutations pass the same token in `X-CSRFToken`.
- Reservations validate their date, slot, duplicate booking, menu availability, and meal stock in the service layer.
- `db.create_all()` bootstraps an empty local database. For long-lived deployments, add and apply versioned Alembic migrations before evolving the schema.
- SQLite is intended for a single-instance pilot. Move to PostgreSQL before multi-instance deployment or sustained concurrent writes.
- Set `SECRET_KEY`, `ADMIN_PASSWORD`, HTTPS cookie settings, and a production database URL through the deployment environment.
