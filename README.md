# ResQSwarm — Autonomous Emergency Response & Supply Chain Logistics Swarm

**Selected Vertical:** `PSO2` – Autonomous Emergency Response & Supply Chain Logistics Swarm

## Problem Statement

During large-scale natural disasters such as floods, cyclones, and earthquakes, emergency coordination teams face fragmented incident reports, rapidly changing road closures, limited relief inventories, and capacity-constrained rescue fleets. **ResQSwarm** solves this by coordinating six autonomous AI and optimization agents on a unified real-time platform—turning raw emergency reports into prioritized resource allocations, Google OR-Tools optimized delivery routes, and human-supervised relief operations.

---

## System Architecture

```text
Emergency Incidents / Simulation Centre
        │
        ▼
[1] Disaster Detection Agent        (Signal ingestion & deduplication)
        │
        ▼
[2] Incident Assessment Agent       (Gemini structured JSON + Weather risk triage)
        │
        ▼
[3] Resource Allocation Agent       (Zero-over-allocation priority depot matching)
        │
        ▼
[4] Logistics Planning Agent        (Vehicle capacity & flood-readiness matching)
        │
        ▼
[5] Route Optimisation Agent        (Google OR-Tools VRP + road blockage detours)
        │
        ▼
[6] Coordination Agent              (Unified delivery schedule + Human Approval Gate)
        │
        ▼
Supervisor Approval ──► Live Fleet Dispatch ──► Monitoring & Analytics (WebSockets)
```

---

## Agent Responsibilities

| Agent | Module | Responsibilities |
| :--- | :--- | :--- |
| **1. Disaster Detection Agent** | `backend/app/agents/disaster_detection.py` | Ingests incoming emergency signals, deduplicates incident zones, and verifies coordinates and exposure counts. |
| **2. Incident Assessment Agent** | `backend/app/agents/disaster_intelligence.py` | Analyses disaster type, affected population, vulnerable groups, and weather conditions to compute severity, urgency (1–100), priority rank, and supply needs. |
| **3. Resource Allocation Agent** | `backend/app/agents/resource_management.py` | Tracks Food, Drinking Water, Medical Supplies, Blankets, and Rescue Equipment across regional warehouses; assigns nearest stock by priority while preventing over-allocation and flagging shortfalls. |
| **4. Logistics Planning Agent** | `backend/app/agents/fleet_management.py` | Tracks rescue vehicle availability, capacity, and flood capability; assigns suitable units to each delivery leg. |
| **5. Route Optimisation Agent** | `backend/app/agents/route_optimization.py` | Computes shortest feasible delivery routes using Google OR-Tools `RoutingModel` and dynamically recalculates detours when road blockages occur. |
| **6. Coordination Agent** | `backend/app/agents/relief_coordination.py` | Combines agent outputs into a unified relief plan with decision explanations, enforces human-in-the-loop dispatch approval, and tracks delivery resolution. |

---

## Algorithms & Decision-Making Logic

1. **Deterministic Urgency & Resource Demand Scoring:** Evaluates affected population, hazard class, vulnerability indicators, and explicit severity overrides to rank incidents (`priority_rank = 1..N`).
2. **Proximity-Weighted Zero-Over-Allocation Matcher (`backend/app/optimization/allocator.py`):** Iterates through incidents in strict priority order, ranking warehouses by Haversine distance and reserving stock via `min(available, still_needed)`—mathematically guaranteeing non-negative remaining inventory and exact shortage reporting.
3. **Google OR-Tools Vehicle Routing (`backend/app/optimization/vrp_solver.py`):** Builds an integer distance matrix across depots and destinations (`pywrapcp.RoutingModel` with `PATH_CHEAPEST_ARC` and `GUIDED_LOCAL_SEARCH`) while injecting bypass waypoints and distance penalties around active road closures.
4. **Human-in-the-Loop Dispatch Gate:** Inventory deductions and vehicle dispatches only commit upon explicit supervisor approval (`POST /api/operations/{id}/approve`), ensuring AI recommendations remain human-supervised.

---

## Technologies Used

- **Frontend:** React 18, TypeScript, Tailwind CSS, Lucide Icons, Vite
- **Backend:** Python 3.14, FastAPI, Pydantic v2, Uvicorn, WebSockets
- **Optimization:** Google OR-Tools (`ortools.constraint_solver.pywrapcp`)
- **AI & Cloud Adapters:** Google Gemini (`google-genai`), Google Maps Platform, Firebase Auth & Firestore (with deterministic local mock adapters when keys are omitted)
- **Testing:** Pytest, `pytest-asyncio`, FastAPI `TestClient`

---

## Installation Instructions

### Prerequisites
- Python 3.11+
- Node.js 18+

### 1. Backend Setup

```bash
cd backend
python -m venv .venv

# Windows:
.venv\Scripts\activate
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 2. Frontend Setup

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

Open `http://localhost:5173`.

---

## Environment Variables

All secrets are loaded from environment variables and **never** committed or exposed by backend endpoints.

### Backend (`backend/.env`)
- `DEMO_MODE=true` — Enables deterministic local adapters when external API credentials are absent.
- `GEMINI_API_KEY=` — Optional server-side Google Gemini API key.
- `GOOGLE_MAPS_SERVER_API_KEY=` — Optional server-side Google Maps Distance Matrix key.
- `OPENWEATHER_API_KEY=` — Optional OpenWeatherMap API key (falls back to simulated weather if blank).
- `FIREBASE_PROJECT_ID=` / `FIREBASE_CREDENTIALS_PATH=` — Optional Firebase Admin SDK config.
- `REQUIRE_AUTH=false` — Set `true` in production to enforce Bearer token authentication on approval endpoints.

### Frontend (`frontend/.env.local`)
- `VITE_API_BASE_URL=` / `VITE_WS_BASE_URL=` — Optional backend URL overrides (Vite proxies `/api` in dev).
- `VITE_GOOGLE_MAPS_API_KEY=` — Optional HTTP-referrer-restricted Google Maps JS API key (falls back to clean light-theme vector map when blank).
- `VITE_FIREBASE_*` — Optional Firebase Web SDK public client config.

---

## How to Run the Simulation

1. Open **Simulation Centre** in the left sidebar.
2. Select a **Disaster** (e.g., Flood, Earthquake, Cyclone), choose a **Location**, and set **Severity** & **Affected Population**.
3. Click **Trigger Simulation** (or click **Run 3-Location Flood Demo**).
4. Watch the 8-step timeline execute in real time:
   `Disaster Detection → Incident Assessment → Resource Allocation → Logistics Planning → Route Optimisation → Dispatch → Delivery → Resolution`
5. Inspect live updates on the **Live Emergency Map**, **Swarm Agents**, **Resource Inventory**, **Logistics & Routes**, and **Reports & Analytics**.

---

## Testing Instructions

Run the backend unit & integration test suite:

```bash
backend\.venv\Scripts\pytest.exe -c backend\pytest.ini backend\tests -v
```

Run the frontend TypeScript check & production build:

```bash
cd frontend
npm run build
```

---

## Assumptions & Limitations

- Warehouse stocks, hospital capacities, shelter occupancies, vehicle telemetry, and offline weather baselines are seeded regional simulation data for demonstration and evaluation.
- When `GEMINI_API_KEY`, `GOOGLE_MAPS_SERVER_API_KEY`, `OPENWEATHER_API_KEY`, or Firebase credentials are omitted, deterministic local mock adapters operate seamlessly without external network dependencies.
- Physical emergency dispatch is simulated; no real-world vehicles or agencies are contacted.
