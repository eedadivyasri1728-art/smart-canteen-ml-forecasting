# Data / Backend Schema — SmartCanteen

Database: SQLite (SQLAlchemy models; portable to PostgreSQL). All timestamps stored in UTC. Primary keys are integer autoincrement.

## 1. ER Diagram

```mermaid
erDiagram
    USERS ||--o{ RESERVATIONS : makes
    TIME_SLOTS ||--o{ RESERVATIONS : hosts
    RESERVATIONS ||--|{ RESERVATION_ITEMS : contains
    MEALS ||--o{ RESERVATION_ITEMS : ordered_as
    MEALS ||--o{ DAILY_MENU : offered_in
    MEALS ||--o{ DEMAND_HISTORY : has
    MEALS ||--o{ PREDICTIONS : forecast_for
    TIME_SLOTS ||--o{ SLOT_LOAD_HISTORY : measured_in
    MODEL_RUNS ||--o{ PREDICTIONS : produced

    USERS {
        int id PK
        string name
        string email UK
        string password_hash
        string role
        bool is_active
        datetime created_at
    }
    MEALS {
        int id PK
        string name UK
        string category
        decimal price
        bool is_veg
        string description
        bool is_active
    }
    DAILY_MENU {
        int id PK
        date menu_date
        int meal_id FK
        int portions_total
        int portions_remaining
    }
    TIME_SLOTS {
        int id PK
        time start_time
        time end_time
        int capacity
        bool is_active
    }
    RESERVATIONS {
        int id PK
        int user_id FK
        int slot_id FK
        date reservation_date
        string status
        string pickup_code
        datetime created_at
        datetime cancelled_at
        datetime collected_at
    }
    RESERVATION_ITEMS {
        int id PK
        int reservation_id FK
        int meal_id FK
        int quantity
        decimal unit_price
    }
    DEMAND_HISTORY {
        int id PK
        date date
        int meal_id FK
        int quantity_sold
        int day_of_week
        bool is_exam_week
        bool is_holiday
    }
    SLOT_LOAD_HISTORY {
        int id PK
        date date
        int slot_id FK
        int reservations_count
        int day_of_week
    }
    PREDICTIONS {
        int id PK
        date target_date
        int meal_id FK
        float predicted_qty
        int model_run_id FK
        datetime created_at
    }
    MODEL_RUNS {
        int id PK
        string model_type
        float mae
        float rmse
        float r2
        int train_rows
        datetime trained_at
        string artifact_path
    }
```

## 2. Table Definitions

### 2.1 `users`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| id | INTEGER | PK | |
| name | VARCHAR(80) | NOT NULL | 2–80 chars |
| email | VARCHAR(120) | NOT NULL, UNIQUE, lowercase | Validated format |
| password_hash | VARCHAR(255) | NOT NULL | Never returned by API |
| role | VARCHAR(10) | NOT NULL, CHECK IN ('student','admin') | default `student` |
| is_active | BOOLEAN | NOT NULL, default 1 | Soft-disable |
| created_at | DATETIME | NOT NULL, default now UTC | |

### 2.2 `meals`
| Column | Type | Constraints |
|---|---|---|
| id | INTEGER | PK |
| name | VARCHAR(100) | NOT NULL, UNIQUE |
| category | VARCHAR(30) | NOT NULL, CHECK IN ('breakfast','lunch','snack','beverage','dessert') |
| price | NUMERIC(8,2) | NOT NULL, CHECK >= 0 |
| is_veg | BOOLEAN | NOT NULL, default 1 |
| description | VARCHAR(255) | NULL |
| is_active | BOOLEAN | NOT NULL, default 1 |

### 2.3 `daily_menu`
| Column | Type | Constraints |
|---|---|---|
| id | INTEGER | PK |
| menu_date | DATE | NOT NULL |
| meal_id | INTEGER | FK → meals.id, NOT NULL |
| portions_total | INTEGER | NOT NULL, CHECK > 0 |
| portions_remaining | INTEGER | NOT NULL, CHECK >= 0 AND <= portions_total |

Unique: `(menu_date, meal_id)`. Index: `menu_date`.

### 2.4 `time_slots`
| Column | Type | Constraints |
|---|---|---|
| id | INTEGER | PK |
| start_time | TIME | NOT NULL |
| end_time | TIME | NOT NULL, CHECK > start_time |
| capacity | INTEGER | NOT NULL, CHECK > 0 | max reservations per slot per day |
| is_active | BOOLEAN | NOT NULL, default 1 |

Unique: `(start_time, end_time)`.

### 2.5 `reservations`
| Column | Type | Constraints |
|---|---|---|
| id | INTEGER | PK |
| user_id | INTEGER | FK → users.id, NOT NULL |
| slot_id | INTEGER | FK → time_slots.id, NOT NULL |
| reservation_date | DATE | NOT NULL |
| status | VARCHAR(12) | NOT NULL, CHECK IN ('confirmed','cancelled','collected','no_show') |
| pickup_code | VARCHAR(6) | NOT NULL |
| created_at | DATETIME | NOT NULL |
| cancelled_at | DATETIME | NULL |
| collected_at | DATETIME | NULL |

Unique: `(reservation_date, pickup_code)`. Indexes: `(user_id, reservation_date)`, `(slot_id, reservation_date, status)`.
Slot occupancy is derived: `COUNT(*) WHERE slot_id=? AND reservation_date=? AND status IN ('confirmed','collected')`. No denormalised counter (avoids drift).

### 2.6 `reservation_items`
| Column | Type | Constraints |
|---|---|---|
| id | INTEGER | PK |
| reservation_id | INTEGER | FK → reservations.id ON DELETE CASCADE |
| meal_id | INTEGER | FK → meals.id |
| quantity | INTEGER | NOT NULL, CHECK BETWEEN 1 AND 5 |
| unit_price | NUMERIC(8,2) | NOT NULL (snapshot at booking) |

Unique: `(reservation_id, meal_id)`.

### 2.7 `demand_history` (ML training source)
| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| date | DATE NOT NULL | |
| meal_id | FK meals | |
| quantity_sold | INTEGER NOT NULL ≥ 0 | target variable |
| day_of_week | INTEGER 0–6 | denormalised for speed |
| is_exam_week | BOOLEAN | |
| is_holiday | BOOLEAN | |

Unique: `(date, meal_id)`. Populated nightly from `reservation_items` (collected + confirmed) and by the seed script.

### 2.8 `slot_load_history`
| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| date | DATE | |
| slot_id | FK time_slots | |
| reservations_count | INTEGER ≥ 0 | |
| day_of_week | INTEGER 0–6 | |

Unique: `(date, slot_id)`.

### 2.9 `model_runs`
| Column | Type |
|---|---|
| id | INTEGER PK |
| model_type | VARCHAR(40) |
| mae, rmse, r2 | FLOAT |
| train_rows | INTEGER |
| trained_at | DATETIME |
| artifact_path | VARCHAR(255) |

### 2.10 `predictions`
| Column | Type |
|---|---|
| id | INTEGER PK |
| target_date | DATE |
| meal_id | FK meals |
| predicted_qty | FLOAT ≥ 0 |
| model_run_id | FK model_runs |
| created_at | DATETIME |

Unique: `(target_date, meal_id, model_run_id)`.

## 3. Relationships Summary

| From | To | Cardinality | On delete |
|---|---|---|---|
| users → reservations | 1:N | RESTRICT (users are soft-disabled) |
| time_slots → reservations | 1:N | RESTRICT |
| reservations → reservation_items | 1:N | CASCADE |
| meals → reservation_items | 1:N | RESTRICT |
| meals → daily_menu | 1:N | RESTRICT |
| model_runs → predictions | 1:N | CASCADE |

Meals and slots are **deactivated, never hard-deleted**, to preserve history.

## 4. Validation Rules

| Rule | Where enforced |
|---|---|
| Email format + uniqueness (case-insensitive) | Form + DB unique |
| Password ≥ 8 chars, ≥ 1 letter and 1 digit | Form validator |
| Reservation date ∈ [today, today+2] | Service layer |
| Reservation must have ≥ 1 item, ≤ 5 distinct meals | Service layer |
| Qty per item 1–5 | Service + CHECK |
| Meal must be on `daily_menu` for that date with enough portions | Service (in transaction) |
| Slot not full, not past start time | Service (in transaction) |
| One active reservation per user per slot per date | Service |
| Cancel only before cutoff and only own reservation (admin may cancel any) | Service |
| Pickup code: 6 chars from `ABCDEFGHJKMNPQRSTUVWXYZ23456789` | `utils/codes.py` |

## 5. Role and Permission Matrix

| Resource / Action | Anonymous | Student | Admin |
|---|:--:|:--:|:--:|
| Register / login | ✅ | — | — |
| View menu & slots | ❌ | ✅ | ✅ |
| View slot recommendations | ❌ | ✅ | ✅ |
| Create reservation | ❌ | ✅ (self) | ✅ (on behalf, optional) |
| View own reservations | ❌ | ✅ | ✅ |
| View all reservations | ❌ | ❌ | ✅ |
| Cancel reservation | ❌ | ✅ own, before cutoff | ✅ any |
| Mark collected | ❌ | ❌ | ✅ |
| CRUD meals / daily menu / slots | ❌ | ❌ | ✅ |
| View forecast & analytics | ❌ | ❌ | ✅ |
| Retrain model | ❌ | ❌ | ✅ |
| Manage users | ❌ | ❌ | ✅ (deactivate only) |

## 6. Indexing Summary
- `users(email)` unique
- `daily_menu(menu_date, meal_id)` unique
- `reservations(slot_id, reservation_date, status)`
- `reservations(user_id, reservation_date)`
- `demand_history(date, meal_id)` unique
- `slot_load_history(date, slot_id)` unique

## 7. Seed Data
- 1 admin, 20 students.
- ~15 meals across categories.
- 16 slots (11:00–15:00, 15-min windows, capacity 40).
- 90 days of synthetic `demand_history` and `slot_load_history` with weekly seasonality, exam-week uplift, and a lunch peak at 12:30–13:15.
