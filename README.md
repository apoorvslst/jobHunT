# `jobHunT` — Real-Time Intern & Fresher Tech Job Portal & Recruiter Outreach Platform

A real-time job & internship aggregator built for **3rd/4th-year CSE, ECE, and AI/ML college students and freshers (0–1 YOE)** with resume-driven direct recruiter cold outreach.

Tailored for fast discovery: polls public Applicant Tracking Systems (**Greenhouse**, **Lever**, **Ashby**, **SmartRecruiters**), **Hacker News**, and career feeds directly via JSON APIs, extracts direct recruiter emails & phone numbers, and streams new drops live to the browser without page reloads.

---

## Key Features

- **Real-Time Job Drops (Server-Sent Events):** As soon as companies publish new intern/fresher roles, they are pushed live to connected browsers and prepended to your table with a `NEW` badge.
- **Strict Student & Fresher Filtering:** Automatically filters out Senior, Staff, Lead, Manager, and 2+ YOE roles. Dedicated tracks for **AI/ML**, **Full Stack**, **Backend**, **Frontend**, **ECE / Embedded / Firmware**, and **SWE Core**.
- **Recruiter Contact Extraction:** Scrapes and de-obfuscates verified recruiter emails (`careers@`, `talent@`, `hiring@`) and phone numbers/WhatsApp lines with 1-click clipboard copy.
- **Minimal, Anti-Slop Interface:** Zero marketing heroes, zero neon gradients, zero bulky cards. Clean, dense utility table inspired by Linear and Hacker News with keyboard navigation (`/`, `j`/`k`, `Enter`, `Esc`).
- **Free & Zero-Key Required:** Operates 100% free with 0 API keys required. Includes optional support for GitHub Tokens, Adzuna API, and Telegram/Discord push alerts.
- **Instant Search:** Powered by SQLite with `WAL` mode and `FTS5` full-text search across titles, companies, locations, skills, and recruiter emails.

---

## Architecture & Directory Structure

```text
jobh/
├── README.md
├── .env.example
├── backend/
│   ├── config/
│   │   └── sources.json             # Seeded ATS boards, HN queries & feeds
│   ├── app/
│   │   ├── main.py                  # FastAPI lifespan & static SPA mounting
│   │   ├── config.py                # Pydantic settings from .env
│   │   ├── database.py              # SQLite + FTS5 full-text virtual table & triggers
│   │   ├── models.py                # Pydantic schemas (JobSummary, JobDetail, etc.)
│   │   ├── event_bus.py             # In-memory SSE pub/sub queue manager
│   │   ├── services/
│   │   │   ├── classifier.py        # Student eligibility gate & track classification
│   │   │   ├── contact_extractor.py # Email & phone extraction via phonenumbers & BeautifulSoup
│   │   │   ├── notifier.py          # Discord & Telegram webhook alerts
│   │   │   └── poller.py            # Async scheduler coordinating scraper adapters
│   │   ├── scrapers/                # 9 adapters: Greenhouse, Lever, Ashby, SmartRecruiters, HN, etc.
│   │   └── routes/                  # /api/jobs, /api/stream, /api/sources, /api/health
│   └── tests/                       # Complete pytest suite (classifier, contacts, API)
└── frontend/
    ├── src/
    │   ├── App.tsx                  # Root state orchestration
    │   ├── hooks/useJobStream.ts    # SSE auto-reconnect, audio chime & desktop notifications
    │   └── components/
    │       ├── Header.tsx           # Search input, live SSE dot, audio/notification toggles
    │       ├── FilterBar.tsx        # Level, Track, Contact-only & Remote chips
    │       ├── JobTable.tsx         # Dense row table with 1-click contact copy
    │       ├── JobDrawer.tsx        # Slide-over full description & contact view
    │       └── SourcesModal.tsx     # Add/toggle company ATS boards & test URLs
    └── dist/                        # Production build
```

---

## Quick Start Guide

### Prerequisites
- Python 3.11+
- Node.js 18+ & npm

### 1. Backend Setup & Run

In a terminal:
```powershell
cd c:\Users\apoor\Desktop\jobh\backend

# Activate virtual environment
.\.venv\Scripts\Activate.ps1

# (Optional) Copy environment variables
Copy-Item ..\.env.example .\.env

# Run FastAPI backend with Uvicorn
$env:PYTHONPATH = "."
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
The backend initializes the SQLite database at `backend/data/jobh.db`, seeds ~28 public ATS boards, and begins polling.

### 2. Frontend Development Server

In a second terminal:
```powershell
cd c:\Users\apoor\Desktop\jobh\frontend

# Start Vite dev server
npm run dev
```
Open **`http://localhost:5173`** in your browser. The Vite proxy forwards `/api/*` and `/api/stream` to the FastAPI backend at `http://127.0.0.1:8000`.

### 3. Production Single-Server Mode

The frontend is pre-built into `frontend/dist`. You can run the entire portal on a single port (`8000`):
```powershell
cd c:\Users\apoor\Desktop\jobh\backend
$env:PYTHONPATH = "."
uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Open **`http://127.0.0.1:8000`** in your browser.

---

## Keyboard Shortcuts

| Key | Action |
|---|---|
| `/` | Focus search input from anywhere on the page |
| `Esc` | Clear search or close slide-over detail drawer / sources modal |
| `j` / `k` | Navigate selection down / up through job rows |
| `Enter` | Open detail drawer for the currently selected job |

---

## Configuration & Optional Free API Keys

The portal runs 100% key-free. If desired, you can add free keys in `.env`:

```dotenv
# Core
HOST=127.0.0.1
PORT=8000
DB_PATH=./data/jobh.db

# Polling Interval
POLL_TICK_SECONDS=15
MAX_CONCURRENT_POLLS=8

# Optional Free GitHub Token (Increases rate limit from 60 -> 5000 req/hr)
GITHUB_TOKEN=

# Optional Free Adzuna Keys (For additional Indian & global fresher listings)
ADZUNA_APP_ID=
ADZUNA_APP_KEY=
ADZUNA_COUNTRIES=in,us

# Optional Instant Mobile/Desktop Push Alerts
DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/...
TELEGRAM_BOT_TOKEN=
TELEGRAM_CHAT_ID=
NOTIFY_MIN_SCORE=65

# Company Careers Contact Probe
ENABLE_CAREERS_PAGE_PROBE=true
```

---

## Adding Custom Companies to Poll

You can add any company that uses Greenhouse, Lever, Ashby, or SmartRecruiters directly from the UI:
1. Click the **Sources** button in the top right.
2. Click **Add Company Board**.
3. Choose the adapter (e.g. `Greenhouse`) and enter the company slug:
   - For `boards.greenhouse.io/anthropic` → Enter `anthropic`
   - For `jobs.lever.co/mistral` → Enter `mistral`
   - For `jobs.ashbyhq.com/linear` → Enter `linear`
4. Click **Test & Save Source**. The system automatically verifies the board URL and performs an initial scrape immediately.

---

## Running Automated Tests

Run the full backend test suite covering the classifier, contact extractor, and API endpoints:
```powershell
cd c:\Users\apoor\Desktop\jobh\backend
.\.venv\Scripts\Activate.ps1
pytest
```
All tests run with in-memory / test SQLite databases and execute in ~1 second.

---

## 🚀 Free 1-Click Deployment (Render / Railway / Docker)

### Option 1: Render.com (100% Free)
1. Sign in to [Render.com](https://render.com) with GitHub.
2. Click **New +** → **Web Service** → Select `apoorvslst/jobHunT`.
3. Render automatically picks up `render.yaml` or you can select:
   - **Environment**: `Python 3`
   - **Build Command**: `cd frontend && npm install && npm run build && cd ../backend && pip install -r requirements.txt`
   - **Start Command**: `cd backend && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
4. Click **Deploy**.

### Option 2: Docker
```bash
docker build -t jobhunt .
docker run -p 8000:8000 jobhunt
```
Navigate to `http://localhost:8000`.
