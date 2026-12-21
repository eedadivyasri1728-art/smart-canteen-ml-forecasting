# UML Diagrams — SmartCanteen

All diagrams use Mermaid (renders on GitHub, VS Code with Mermaid extension, and mermaid.live). Export to PNG/SVG for reports.

## 1. Use Case Diagram

Mermaid has no native use-case type, so it is drawn as a flowchart with actors and use-case ovals.

```mermaid
flowchart LR
    Student(["👤 Student"])
    Admin(["🧑‍🍳 Admin"])
    MLsys(["🤖 ML Service"])

    subgraph SYS["SmartCanteen System"]
        UC1((Register / Login))
        UC2((View Menu))
        UC3((View Slots & Crowd Level))
        UC4((Get Slot Recommendation))
        UC5((Reserve Meal))
        UC6((Cancel Reservation))
        UC7((View My Reservations))
        UC8((Manage Meals))
        UC9((Plan Daily Menu))
        UC10((Manage Slots))
        UC11((Verify & Mark Collected))
        UC12((View Analytics Dashboard))
        UC13((View Demand Forecast))
        UC14((Retrain Model))
        UC15((Predict Meal Popularity))
    end

    Student --- UC1 & UC2 & UC3 & UC5 & UC6 & UC7
    Admin --- UC1 & UC8 & UC9 & UC10 & UC11 & UC12 & UC13 & UC14
    UC3 -. include .-> UC4
    UC5 -. include .-> UC3
    UC9 -. include .-> UC13
    UC13 -. include .-> UC15
    UC14 --- MLsys
    UC15 --- MLsys
    UC4 --- MLsys
```

### Use case descriptions (key ones)

| UC | Name | Actor | Pre-condition | Main flow | Post-condition |
|---|---|---|---|---|---|
| UC5 | Reserve Meal | Student | Logged in; menu & slots exist | Choose meals → choose slot → confirm → system books → show code | Reservation `confirmed`; stock & slot capacity updated |
| UC6 | Cancel Reservation | Student | Reservation confirmed; before cutoff | Select → confirm cancel | Status `cancelled`; stock restored |
| UC9 | Plan Daily Menu | Admin | Meals exist | Pick date → view forecast → set portions → save | Daily menu saved |
| UC11 | Verify & Collect | Admin | Reservation confirmed, today | Enter code → verify → mark collected | Status `collected` |
| UC14 | Retrain Model | Admin | ≥ 14 days history | Click retrain → train → store metrics → activate model | New `model_runs` row, artifact saved |

## 2. Sequence Diagrams

### 2.1 Reserve a meal

```mermaid
sequenceDiagram
    actor S as Student
    participant UI as Browser UI
    participant API as Flask API
    participant RS as ReservationService
    participant DB as SQLite
    participant ML as MLService

    S->>UI: Select meals, open slot picker
    UI->>API: GET /api/v1/slots?date=D
    API->>ML: recommend_slots(D)
    ML->>DB: read slot_load_history + current bookings
    ML-->>API: ranked slots with crowd & recommended flag
    API-->>UI: slots JSON
    S->>UI: Choose slot, confirm
    UI->>API: POST /api/v1/reservations {slot, items}
    API->>RS: create_reservation(user, payload)
    RS->>DB: BEGIN IMMEDIATE
    RS->>DB: check slot occupancy & portions_remaining
    alt capacity and stock OK
        RS->>DB: decrement portions, insert reservation + items
        RS->>DB: COMMIT
        RS-->>API: reservation + pickup_code
        API-->>UI: 201 Created
        UI-->>S: Confirmation screen with code
    else slot full or out of stock
        RS->>DB: ROLLBACK
        RS-->>API: SLOT_FULL / OUT_OF_STOCK
        API-->>UI: 409 error
        UI-->>S: "Slot just filled — pick another"
    end
```

### 2.2 Admin plans tomorrow's menu with forecast

```mermaid
sequenceDiagram
    actor A as Admin
    participant UI as Admin UI
    participant API as Flask API
    participant ML as MLService
    participant DB as SQLite

    A->>UI: Open Daily Menu, pick tomorrow
    UI->>API: GET /admin/menu?date=D
    API->>ML: predict_demand(D)
    ML->>DB: load features (history, weekday, exam flag)
    ML->>ML: model.predict(features)
    ML->>DB: upsert predictions
    ML-->>API: predicted_qty per meal
    API-->>UI: menu + suggested_portions
    A->>UI: Adjust portions, Save
    UI->>API: PUT /admin/menu?date=D
    API->>DB: validate (>= booked) and upsert daily_menu
    API-->>UI: 200 OK
```

### 2.3 Model retraining

```mermaid
sequenceDiagram
    actor A as Admin
    participant API as Flask API
    participant ML as MLService
    participant DB as SQLite
    participant FS as Artifact Store

    A->>API: POST /admin/model/retrain
    API->>ML: train()
    ML->>DB: SELECT demand_history (+ aggregate new data)
    ML->>ML: feature engineering, time-based split
    ML->>ML: fit Ridge / RandomForest, evaluate MAE RMSE R2
    ML->>FS: save model.joblib
    ML->>DB: INSERT model_runs
    ML-->>API: metrics
    API-->>A: 200 {mae, rmse, r2}
```

### 2.4 Login

```mermaid
sequenceDiagram
    actor U as User
    participant API as Auth Blueprint
    participant DB as SQLite
    U->>API: POST /auth/login (email, password)
    API->>DB: SELECT user by email
    DB-->>API: user + password_hash
    API->>API: check_password_hash
    alt valid and active
        API-->>U: Set session cookie, redirect by role
    else invalid
        API-->>U: Generic error "Invalid email or password"
    end
```

## 3. Activity Diagrams

### 3.1 Student reservation flow

```mermaid
flowchart TD
    A([Start]) --> B{Logged in?}
    B -- No --> C[Login / Register] --> D
    B -- Yes --> D[View menu]
    D --> E[Add meals to cart]
    E --> F{Cart not empty?}
    F -- No --> E
    F -- Yes --> G[Open slot picker]
    G --> H{Selected slot High load?}
    H -- Yes --> I[Show quieter alternative]
    I --> J{Switch?}
    J -- Yes --> K[Select recommended slot]
    J -- No --> L[Keep slot]
    H -- No --> L
    K --> M[Review and confirm]
    L --> M
    M --> N[System validates stock and capacity]
    N --> O{Valid?}
    O -- No --> P[Show error and refresh slots] --> G
    O -- Yes --> Q[Create reservation and pickup code]
    Q --> R[Show confirmation]
    R --> S([End])
```

### 3.2 Admin daily operations

```mermaid
flowchart TD
    A([Start of day]) --> B[Login to dashboard]
    B --> C[Review forecast for tomorrow]
    C --> D[Set portions per meal]
    D --> E[Confirm slot capacities]
    E --> F[Publish menu]
    F --> G{Service time}
    G --> H[Student arrives with code]
    H --> I[Verify code]
    I --> J{Valid and today?}
    J -- No --> K[Reject / advise student] --> G
    J -- Yes --> L[Mark collected]
    L --> M{More students?}
    M -- Yes --> G
    M -- No --> N[End-of-day: mark no-shows]
    N --> O[Nightly job: update demand_history]
    O --> P([End])
```

### 3.3 ML pipeline activity

```mermaid
flowchart TD
    A([Trigger: CLI or admin button]) --> B[Load demand_history]
    B --> C{Rows >= 14 days?}
    C -- No --> D[Use fallback moving average] --> Z([End])
    C -- Yes --> E[Feature engineering]
    E --> F[Time-based train/test split]
    F --> G[Train candidate models]
    G --> H[Evaluate MAE RMSE R2]
    H --> I{Better than current?}
    I -- Yes --> J[Save artifact and activate]
    I -- No --> K[Keep current model]
    J --> L[Log model_runs]
    K --> L
    L --> Z
```

## 4. Class Diagram

```mermaid
classDiagram
    class User {
        +int id
        +str name
        +str email
        +str password_hash
        +str role
        +bool is_active
        +set_password(pw)
        +check_password(pw) bool
        +is_admin() bool
    }
    class Meal {
        +int id
        +str name
        +str category
        +Decimal price
        +bool is_veg
        +bool is_active
    }
    class DailyMenu {
        +int id
        +date menu_date
        +int portions_total
        +int portions_remaining
    }
    class TimeSlot {
        +int id
        +time start_time
        +time end_time
        +int capacity
        +bool is_active
        +occupancy(date) int
    }
    class Reservation {
        +int id
        +date reservation_date
        +str status
        +str pickup_code
        +datetime created_at
        +cancel()
        +mark_collected()
        +total() Decimal
    }
    class ReservationItem {
        +int id
        +int quantity
        +Decimal unit_price
    }
    class DemandHistory {
        +date date
        +int quantity_sold
        +int day_of_week
        +bool is_exam_week
    }
    class Prediction {
        +date target_date
        +float predicted_qty
    }
    class ModelRun {
        +str model_type
        +float mae
        +float rmse
        +float r2
        +datetime trained_at
    }
    class ReservationService {
        +create(user, payload) Reservation
        +cancel(user, id)
        +collect(admin, id)
    }
    class MLService {
        +train() ModelRun
        +predict_demand(date) list
        +recommend_slots(date) list
    }

    User "1" --> "*" Reservation : makes
    TimeSlot "1" --> "*" Reservation : hosts
    Reservation "1" *-- "1..*" ReservationItem : contains
    Meal "1" --> "*" ReservationItem : ordered as
    Meal "1" --> "*" DailyMenu : offered in
    Meal "1" --> "*" DemandHistory : history
    Meal "1" --> "*" Prediction : forecast
    ModelRun "1" --> "*" Prediction : produced
    ReservationService ..> Reservation : creates
    ReservationService ..> DailyMenu : updates stock
    MLService ..> DemandHistory : reads
    MLService ..> ModelRun : writes
```

## 5. Component / Deployment Diagram

```mermaid
flowchart TB
    subgraph Client
        B[Browser]
    end
    subgraph Azure["Azure App Service (Linux)"]
        G[gunicorn] --> F[Flask app]
        F --> M[(model.joblib)]
        F --> D[(SQLite file on /home)]
    end
    GH[GitHub Actions] -->|deploy| Azure
    B -->|HTTPS| G
```

## 6. Diagram Checklist for Submission
- [x] Use case (with includes and actors)
- [x] Sequence: reserve, plan menu, retrain, login
- [x] Activity: student flow, admin ops, ML pipeline
- [x] Class diagram
- [x] State machine (see `flow.md` §6)
- [x] ER diagram (see `schema.md` §1)
- [x] Deployment diagram
