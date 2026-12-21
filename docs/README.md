# SmartCanteen — AI-Powered Canteen Reservation System

Students reserve meals in time slots; simple ML predicts popular meals and recommends quieter mealtimes; admins plan menus from forecasts.

**Stack:** Python (Flask) · SQLite · HTML/CSS/JS · scikit-learn · Chart.js

## Documentation Index

| Doc | Purpose |
|---|---|
| [`prd.md`](prd.md) | Product requirements, users, MVP scope, out-of-scope |
| [`architecture.md`](architecture.md) | Tech stack, folder structure, auth, deployment, decisions |
| [`flow.md`](flow.md) | Screens, navigation, states, edge cases |
| [`design.md`](design.md) | Colours, typography, layout, components |
| [`schema.md`](schema.md) | Tables, relationships, validation, permissions |
| [`api.md`](api.md) | REST API contracts and error codes |
| [`ml.md`](ml.md) | ML features, training, inference, fallback |
| [`uml.md`](uml.md) | Use case, sequence, activity, class, deployment diagrams |
| [`testing.md`](testing.md) | Acceptance tests, security, performance, CI |
| [`phases.md`](phases.md) | Step-by-step build plan |

## Reading Order
`prd` → `architecture` → `schema` → `flow` → `design` → `api` → `ml` → `uml` → `phases` → `testing`

## Quick Start (target state after Phase 0–1)

```bash
git clone <repo> && cd smart-canteen
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
flask db upgrade
python scripts/seed.py
python scripts/train_model.py
flask run
```

Default seeded admin comes from `ADMIN_EMAIL` / `ADMIN_PASSWORD` in `.env`.

## Rendering the UML
Diagrams are Mermaid. View in GitHub, VS Code (Markdown Preview Mermaid Support), or paste into https://mermaid.live to export PNG/SVG.

## Using these docs with an AI coding assistant
Work one phase at a time from `phases.md`. In each prompt, attach the relevant docs and instruct: *"Follow `schema.md` table names and `api.md` contracts exactly; add tests."*
