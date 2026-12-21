# App Flow / User Journey — SmartCanteen

## 1. Screen Inventory

| ID | Screen | Route | Role |
|---|---|---|---|
| P1 | Landing | `/` | Public |
| P2 | Register | `/auth/register` | Public |
| P3 | Login | `/auth/login` | Public |
| S1 | Menu (today/tomorrow tabs) | `/menu` | Student |
| S2 | Slot picker with crowd levels | `/slots?date=` | Student |
| S3 | Review & confirm | `/reserve/review` | Student |
| S4 | Confirmation + pickup code | `/reservations/<id>` | Student |
| S5 | My reservations | `/my/reservations` | Student |
| S6 | Profile | `/profile` | Student |
| A1 | Admin dashboard | `/admin` | Admin |
| A2 | Meals management | `/admin/meals` | Admin |
| A3 | Daily menu planner | `/admin/menu` | Admin |
| A4 | Slots management | `/admin/slots` | Admin |
| A5 | Reservations list + pickup verify | `/admin/reservations` | Admin |
| A6 | Forecast & model | `/admin/forecast` | Admin |
| E1 | 403 / 404 / 500 error pages | — | All |

## 2. Navigation Map

```mermaid
flowchart TD
    P1[Landing] --> P3[Login]
    P1 --> P2[Register]
    P2 -->|success| P3
    P3 -->|student| S1[Menu]
    P3 -->|admin| A1[Admin Dashboard]

    S1 --> S2[Slot Picker]
    S2 --> S3[Review & Confirm]
    S3 -->|confirm| S4[Confirmation + Code]
    S3 -->|edit| S1
    S4 --> S5[My Reservations]
    S5 -->|cancel| S5
    S1 <--> S5
    S1 --> S6[Profile]

    A1 --> A2[Meals]
    A1 --> A3[Daily Menu]
    A1 --> A4[Slots]
    A1 --> A5[Reservations]
    A1 --> A6[Forecast & Model]
    A3 -.uses forecast.-> A6
```

## 3. Primary Journeys

### 3.1 Student: Reserve a meal (happy path)
1. Login → lands on **Menu** (today). Meals show price, veg badge, "🔥 Popular" tag (top 3 predicted), and "Only N left" when remaining ≤ 10.
2. Student adds meals to a cart (qty stepper 1–5). Sticky footer shows total and **Choose time**.
3. **Slot picker** lists slots as cards: time, crowd bar (Low/Med/High), remaining spots. Top 2 low-load slots carry a green **Recommended** chip with a hint ("~40% shorter queue").
4. Student selects a slot → **Review** screen: items, total (pay at pickup), slot, cancellation cutoff note.
5. Confirm → system books atomically → **Confirmation** screen with large pickup code and "Add to calendar" (stretch).
6. Reservation appears in **My reservations** (Upcoming tab).

### 3.2 Student: Cancel
My reservations → Upcoming → **Cancel** → confirm modal → status becomes *cancelled*, portions and slot capacity restored, toast shown. Cancel button hidden/disabled once cutoff passes (tooltip explains).

### 3.3 Student: Avoid the rush (recommendation use)
On slot picker, if chosen slot is **High**, an inline nudge appears: "12:45 is busy. 13:30 is quieter — switch?" with one-tap switch.

### 3.4 Admin: Plan tomorrow's menu
Dashboard → **Daily menu** → date picker (tomorrow) → table of active meals with **Predicted demand** column (from model) → admin sets `portions_total` (default = predicted × 1.1, rounded) → Save.

### 3.5 Admin: Serve a pickup
Reservations → search/enter pickup code → card shows student, items, slot → **Mark collected** → status updates. Wrong/expired code shows an inline error.

### 3.6 Admin: Retrain model
Forecast → **Retrain** → spinner → new MAE/RMSE/R² shown with previous run for comparison; failure shows error and keeps previous model.

## 4. Screen State Matrix

| Screen | Loading | Empty | Error | Success |
|---|---|---|---|---|
| Menu | Skeleton cards | "No menu published for this day yet" + show other day | Retry banner | Cards list |
| Slot picker | Skeleton rows | "No slots available" | Retry banner | Slot cards |
| Review | — | Redirect to Menu if cart empty | Inline error (see §5) | — |
| My reservations | Skeleton | "No reservations yet — Browse menu" | Retry banner | Tabs: Upcoming / Past |
| Admin dashboard | Chart skeletons | "Not enough data yet" per chart | Per-widget error | Charts + KPIs |
| Forecast | Spinner on retrain | "No model trained — using moving average" | Toast + keep old model | Metrics + table |

## 5. Edge Cases and Handling

| # | Scenario | Behaviour |
|---|---|---|
| 1 | Two students book last slot spot simultaneously | Atomic transaction; loser gets "Slot just filled — pick another" and slot list refreshes |
| 2 | Meal sells out between add-to-cart and confirm | Review shows which item is unavailable; offer remove/adjust |
| 3 | Slot start time passes while on Review | Block confirm; message "This slot has started" |
| 4 | Student tries to cancel after cutoff | Rejected with explanation (cutoff time shown) |
| 5 | Duplicate submit (double click / refresh) | Button disabled after click + idempotency via unique (user, slot, date) rule |
| 6 | Session expires mid-flow | Redirect to login with `next` param; cart preserved in `sessionStorage` |
| 7 | Student accesses `/admin` | 403 page |
| 8 | Unauthenticated access to protected page | Redirect to login |
| 9 | Student doesn't show up | Admin end-of-day job marks `no_show`; portions are not restored |
| 10 | Menu not set for date | Student sees empty state; admin dashboard shows a warning banner |
| 11 | Model file missing/corrupt | Fall back to moving average; admin sees "Fallback mode" badge |
| 12 | Insufficient history (< 14 days) | Skip ML, use fallback, show hint in forecast screen |
| 13 | Reserving for past date | Rejected (400) |
| 14 | Admin reduces portions below already-booked amount | Validation error showing booked count |
| 15 | Admin deactivates meal with active reservations | Warn; existing reservations stay valid |
| 16 | Wrong login | Generic "Invalid email or password"; throttle after 5 attempts |
| 17 | Network drop during confirm | Client retries once; on uncertainty, redirect to My reservations to verify |
| 18 | Holiday / canteen closed | Admin marks no slots active; student sees "Canteen closed" |

## 6. Reservation State Machine

```mermaid
stateDiagram-v2
    [*] --> confirmed: book
    confirmed --> cancelled: cancel (before cutoff)
    confirmed --> collected: admin verifies code
    confirmed --> no_show: end-of-day job
    cancelled --> [*]
    collected --> [*]
    no_show --> [*]
```

## 7. Crowd Level Definition

| Level | Load ratio (booked ÷ capacity) | Colour token |
|---|---|---|
| Low | < 0.50 | `--success` |
| Medium | 0.50 – 0.80 | `--warning` |
| High | > 0.80 | `--danger` |

For future dates, load ratio uses **predicted** load (historical mean for that weekday and slot, plus current bookings).

## 8. Accessibility Flow Notes
- Full keyboard path: Menu → Slot → Confirm via Tab/Enter.
- Crowd level is conveyed by **text + icon**, not colour alone.
- Toasts use `role="status"`; errors use `role="alert"` and focus moves to the first error.
