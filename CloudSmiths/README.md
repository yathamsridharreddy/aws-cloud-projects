# LifeSaver (CloudSmiths)

A blood-donation network that connects **donors**, **receivers** (patients / clinics) and
**hospitals / blood banks**. Matching uses blood-group compatibility and distance.

## Features

- **Three account types** with their own dashboards (donor, receiver, hospital).
- **Compatibility-aware matching**: receivers only see donors whose blood group can safely give
  to the group they need. Results are sorted by distance.
- **Request workflow**: receivers send requests, donors accept or decline. Contact details are
  shared only after a donor accepts.
- **Interactive map** (Leaflet + OpenStreetMap) for choosing a location. Users can click, drag the
  pin, search a place, or use GPS. No API key required.
- **Secure accounts**: salted scrypt password hashes, session cookies (HttpOnly, SameSite=Lax),
  role checks on every protected endpoint. Legacy SHA-256 hashes are upgraded on login.

## Project layout

```
CloudSmiths/
├── frontend/          React + Vite single-page app
│   └── src/           pages, components, API client, styles
├── backend/           Flask JSON API
│   ├── app.py         routes and app factory
│   ├── db.py          SQLite connection and migrations
│   ├── security.py    password hashing, session auth helpers
│   ├── validation.py  input validation, compatibility table, distance
│   └── schema.sql     database schema
├── api/index.py       Vercel serverless entry point (exposes the Flask app)
├── tests/             pytest suite for the API
├── requirements.txt   runtime Python dependencies
└── vercel.json        build and routing config for Vercel
```

## Running locally

Requirements: Python 3.10+ and Node.js 20+.

```bash
# 1. Backend API (http://127.0.0.1:8000)
cd CloudSmiths
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
SECRET_KEY=change-me python -m backend.app

# 2. Frontend (http://localhost:5173), proxies /api to the backend
cd CloudSmiths/frontend
npm install
npm run dev
```

Open http://localhost:5173. The SQLite database is created automatically in `CloudSmiths/data/`.

### Tests

```bash
cd CloudSmiths
pytest
```

### Production build

```bash
cd CloudSmiths/frontend && npm ci && npm run build   # outputs frontend/dist
```

## Configuration

| Variable        | Default                        | Purpose                                                                 |
|-----------------|--------------------------------|-------------------------------------------------------------------------|
| `SECRET_KEY`    | random per process             | Signs session cookies. **Set this in production.**                      |
| `DATABASE_PATH` | `data/blood_donation.db`       | SQLite file location.                                                   |
| `PORT`          | `8000`                         | Port for `python -m backend.app`.                                       |
| `API_TARGET`    | `http://127.0.0.1:8000`        | Where the Vite dev server proxies `/api` (frontend `vite.config.js`).   |

## Deploying to Vercel

1. Import the repository and set the **Root Directory** to `CloudSmiths`.
2. Set the `SECRET_KEY` environment variable.
3. Deploy. `vercel.json` builds the React app into `frontend/dist` and routes `/api/*` to the
   Flask function in `api/index.py`.

**Important:** Vercel's filesystem is read-only apart from `/tmp`, so the SQLite database there is
**ephemeral**. Data can disappear when the function is recycled. For durable storage, move the
database to a hosted service (for example Postgres on Supabase) before going live.

## API overview

| Method | Path                               | Who        | Description                                   |
|--------|------------------------------------|------------|-----------------------------------------------|
| POST   | `/api/auth/register/<role>`        | public     | Create a donor, receiver or hospital account  |
| POST   | `/api/auth/login`                  | public     | Log in (`role`, `email`, `password`)          |
| POST   | `/api/auth/logout`                 | any        | End the session                               |
| GET    | `/api/auth/me`                     | any        | Current user or `null`                        |
| GET/PUT| `/api/donor/profile`               | donor      | Read or update donor details                  |
| GET    | `/api/donor/requests`              | donor      | Incoming requests                             |
| PATCH  | `/api/donor/requests/<id>`         | donor      | Accept or decline a pending request           |
| GET/PUT| `/api/receiver/profile`            | receiver   | Read or update receiver details               |
| GET    | `/api/receiver/donors`             | receiver   | Donors by distance (`scope`, `blood_group`)   |
| POST   | `/api/receiver/requests`           | receiver   | Send a request to a donor                     |
| GET    | `/api/receiver/requests`           | receiver   | Sent requests and their status                |
| GET/PUT| `/api/hospital/profile`            | hospital   | Read or update hospital details               |
| GET    | `/api/hospital/donors`             | hospital   | Donor directory and stock totals              |

Errors are returned as JSON: `{"error": "...", "field": "..."}`, with the appropriate HTTP status.
