# LLM meal guide task

This task adds SmartCanteen's optional AI meal guide and its structured menu suggestions.

## Task files

- `backend/app/services/text_generation_service.py` — Groq integration and local fallback suggestions.
- `backend/app/blueprints/api/routes.py` — authenticated `/assistant/menu-insight` endpoint.
- `frontend/src/api.js` — request helper for menu suggestions.
- `frontend/src/App.jsx` — loading interaction and suggestion cards.
- `frontend/src/styles.css` — suggestion and loading UI styles.

These files mirror their paths in the main SmartCanteen app and are intended to be integrated there. The backend needs the main app's models and services; the frontend files use the rest of the main UI components.

Set `GROQ_API_KEY` in the server environment to enable Groq. Without it, the service returns local menu-based suggestions.
