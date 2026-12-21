# PRD — AI-Powered Smart Canteen Reservation System

| Field | Value |
|---|---|
| Product name | SmartCanteen |
| Version | 1.0 (MVP) |
| Owner | Product / AI Architecture |
| Status | Draft for build |

---

## 1. Purpose

College and corporate canteens suffer from three recurring problems:

1. **Long queues at peak times** (everyone eats at 12:30–13:15).
2. **Food waste or stock-outs** because kitchens guess how much of each meal to prepare.
3. **No visibility** for admins into demand patterns.

SmartCanteen lets students **pre-reserve meals in a time slot**, and uses **simple machine learning** to (a) predict which meals will be popular and (b) recommend less crowded mealtimes. Admins get a dashboard to manage menus, slots and view forecasts.

## 2. Goals and Non-Goals

### Goals
- Reduce peak-hour crowding by nudging users to low-load slots.
- Give the kitchen a next-day demand forecast per meal.
- Deliver a complete, demo-able academic/portfolio project with UML artifacts, auth, and a working ML component.

### Non-Goals (see Section 8 for full out-of-scope list)
- Real payment processing.
- Native mobile apps.
- Deep learning / complex MLOps.

## 3. Target Users and Personas

| Persona | Description | Key needs |
|---|---|---|
| **Student (primary)** | 18–25, uses phone between classes, 20–45 min break | Quick reservation, know crowd level, avoid queue |
| **Canteen Admin / Manager** | Runs daily operations | Manage menu, set slot capacity, see forecast, reduce waste |
| **Kitchen Staff (secondary, via admin view)** | Prepares food | Know how many portions to prepare |

## 4. User Stories

### Student
- S1. As a student, I can register and log in so my reservations are tied to me.
- S2. As a student, I can view today's/tomorrow's menu with a "Popular" badge on predicted high-demand meals.
- S3. As a student, I can see slots with crowd level (Low / Medium / High) and a "Recommended" tag.
- S4. As a student, I can reserve one or more meals for a slot.
- S5. As a student, I can view and cancel my upcoming reservations (until cutoff).
- S6. As a student, I can see my reservation history and a pickup code.

### Admin
- A1. As an admin, I can log in to a protected dashboard.
- A2. As an admin, I can create/edit/deactivate meals and set the daily menu with portion limits.
- A3. As an admin, I can configure time slots and capacity.
- A4. As an admin, I can view predicted demand per meal for the next day and compare to actuals.
- A5. As an admin, I can view slot utilization and peak hours.
- A6. As an admin, I can mark reservations as collected (via pickup code).
- A7. As an admin, I can trigger model retraining and see its metrics.

## 5. MVP Features

| # | Feature | Priority | Notes |
|---|---|---|---|
| F1 | Registration / login / logout, role-based (student, admin) | P0 | Session-based, hashed passwords |
| F2 | Menu browsing (daily menu with price, category, veg flag) | P0 | |
| F3 | Slot listing with remaining capacity | P0 | |
| F4 | Create / cancel reservation with capacity checks | P0 | Transactional, no overbooking |
| F5 | Pickup code (6-char) per reservation | P0 | |
| F6 | Admin: meal CRUD, daily menu, slot management | P0 | |
| F7 | Admin: mark collected | P1 | |
| F8 | ML: meal popularity prediction (regression) | P0 | Predict qty for target date |
| F9 | ML: rush-avoidance slot recommendation | P0 | Based on historical slot load |
| F10 | Admin dashboard charts (demand, slot load, trend) | P1 | Chart.js |
| F11 | Retrain model from admin UI + metrics display | P2 | |
| F12 | Seed script generating synthetic history | P0 | Needed for demo/ML |

## 6. Success Metrics

| Metric | Target (demo/pilot) |
|---|---|
| Model MAE on hold-out | < 15% of mean daily meal quantity |
| Slot recommendation adoption | ≥ 30% of reservations in "Recommended" slots (pilot) |
| Reservation flow completion | < 4 clicks from login to confirmation |
| Page load (p95, local) | < 1.5 s |
| Overbooking incidents | 0 |

## 7. Assumptions and Constraints
- Single canteen, single campus.
- Users pay at pickup (cash/UPI outside the system).
- Slots are 15-minute windows between 11:00 and 15:00 (configurable); breakfast/dinner are configurable extensions.
- Historical data is synthetic at first; real data replaces it over time.
- Stack fixed: Python (Flask), SQLite (Firebase optional), HTML/CSS/JS.
- Deployed on a free/low-cost tier (Azure App Service or equivalent).

## 8. Out of Scope (v1)
- Online payments, wallets, refunds.
- Native iOS/Android apps (responsive web only).
- Multi-canteen / multi-tenant support.
- Push notifications, SMS/email OTP (optional stretch: email confirmation).
- Social login (Google/Microsoft SSO) — stretch.
- Complex ML (LSTM, Prophet, deep learning), real-time streaming, feature stores.
- Inventory/supplier management and nutrition tracking.
- Order delivery to seat/hostel.

## 9. Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Little real data → poor model | Weak predictions | Synthetic seed with realistic patterns; fallback to moving average |
| Students ignore recommendations | Low impact | Visible crowd badges, small incentive (e.g., "skip the queue" messaging) |
| Concurrent booking race conditions | Overbooking | DB transaction + capacity check in one atomic operation |
| SQLite write contention | Slow under load | Fine for MVP; schema is portable to PostgreSQL |

## 10. Release Criteria
- All P0 features pass acceptance tests in `testing.md`.
- UML diagrams in `uml.md` match implementation.
- README lets a new dev run the app in under 10 minutes.
