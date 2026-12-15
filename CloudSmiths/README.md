# LifeLink / LifeSaver (CloudSmiths)

A blood-donation network that connects **donors**, **receivers** (patients and clinics) and
**hospitals / blood banks**. A receiver posts a request for a blood group, number of units,
urgency and a needed-by date. The server notifies compatible, available donors nearby. A donor
accepts or declines. Only an accepting donor's phone number and location are shared with the receiver.

This follows the LifeLink concept review and the blood-bank paper it is based on. See
[Scope and deviations](#scope-and-deviations) for what is intentionally not built yet.

## Features

- **Three roles**, each with its own dashboard: donor, receiver, hospital / blood bank.
- **Blood requests**: group, units (1–10), urgency (normal, urgent, critical) and needed-by date.
- **Matching**: available donors whose group can safely give to the requested group, within 50 km,
  nearest first, up to 25 donors notified per request.
- **Consent-gated contact sharing**: a donor's phone and location reach the receiver only after
  the donor accepts. Declined and pending donors stay private.
- **Fulfilment**: a request becomes *fulfilled* once enough donors have accepted for the units
  needed. Receivers can also mark it fulfilled or cancel it.
- **Donor availability**: donors can pause and resume matching from their dashboard.
- **Notifications**: an in-app inbox for every role, plus SMS through Amazon SNS when enabled.
- **Nearby hospitals and blood banks** for receivers, sorted by distance, with a call link and a map link.
- **Hospital directory**: available donors by blood group, with phone numbers hidden.
- **Interactive map** (Leaflet, CARTO Voyager tiles) for picking a location: click, drag, search or GPS.
- **Secure accounts**: scrypt password hashes, HttpOnly session cookies, role checks on every
  protected endpoint. Legacy SHA-256 hashes are upgraded on login.

## Project layout

```
CloudSmiths/
├── frontend/             React + Vite single-page app
│   └── src/              pages, dashboards, components, API client, styles
├── backend/              Flask JSON API
│   ├── app.py            routes, request lifecycle, app factory
│   ├── db.py             SQLite connection, schema creation, migrations
│   ├── schema.sql        tables: donors, receivers, hospitals, blood_requests,
│   │                     request_responses, notifications
│   ├── notifications.py  in-app notifications, SNS SMS (feature flag)
│   ├── security.py       password hashing, sessions, role decorator
│   └── validation.py     input rules, blood-group compatibility, distance
├── api/index.py          Vercel serverless entry point
├── tests/test_api.py     pytest suite (matching, consent, privacy, migrations)
├── Dockerfile            multi-stage image: builds the frontend, serves app with gunicorn
├── requirements.txt      runtime dependencies
├── requirements-aws.txt  adds boto3 for SNS SMS
├── requirements-dev.txt  adds pytest
└── vercel.json           build and routing for Vercel
```

## Running locally

Requirements: Python 3.10+ and Node.js 20+.

```bash
# 1. Backend API (http://127.0.0.1:8000). Serves the built frontend too if it exists.
cd CloudSmiths
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
SECRET_KEY=change-me python -m backend.app

# 2. Frontend dev server (http://localhost:5173), proxies /api to the backend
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

## Docker

```bash
cd CloudSmiths
docker build -t lifelink .
docker run -p 8000:8000 -e SECRET_KEY=change-me -v lifelink-data:/data lifelink
```

The app is then at http://localhost:8000. The database lives in the `lifelink-data` volume.

## Configuration

| Variable          | Default                     | Purpose                                                                                  |
|-------------------|-----------------------------|------------------------------------------------------------------------------------------|
| `SECRET_KEY`      | random per process          | Signs session cookies. **Set it in production**, or sessions reset on every restart.     |
| `DATABASE_PATH`   | `data/blood_donation.db`    | SQLite file location. Docker sets `/data/blood_donation.db`.                             |
| `PORT`            | `8000`                      | Port for `python -m backend.app` and the Docker image.                                   |
| `API_TARGET`      | `http://127.0.0.1:8000`     | Where the Vite dev server proxies `/api` (`frontend/vite.config.js`).                    |
| `AWS_SNS_ENABLED` | off                         | Set to `1` to send SMS through Amazon SNS. Otherwise alerts are logged, not texted.      |
| `AWS_REGION`      | `ap-south-1`                | Region for SNS. Credentials come from the standard AWS environment or IAM role.          |
| `VITE_MAP_TILE_URL` | CARTO Voyager             | Build-time override for the map tile server (`frontend`).                                |

Install `requirements-aws.txt` on the server where `AWS_SNS_ENABLED=1`.
SMS numbers are normalised to E.164. A 10-digit number is treated as Indian (+91).

## How matching and privacy work

1. A receiver posts a request. The server selects donors who are **available** and whose group
   can give to the requested group (see the table in `backend/validation.py`).
2. Donors within **50 km** of the receiver are ranked by Haversine distance and capped at 25.
3. Each matched donor gets a pending response, an in-app notification, and an SMS if SNS is on.
4. Donor directories (receiver's and hospital's) never include phone numbers or emails.
5. When a donor **accepts**, the receiver sees that donor's phone, email and location.
   Before that, no contact details are returned to the receiver. Declined donors' details stay private.
6. Accepting is refused once the request is closed or enough donors have already accepted.

## Deploying to Vercel

1. Import the repository and set the **Root Directory** to `CloudSmiths`.
2. Set `SECRET_KEY`.
3. Deploy. `vercel.json` builds the React app into `frontend/dist` and routes `/api/*` to the
   Flask function in `api/index.py`.

**Important:** Vercel's filesystem is read-only except for `/tmp`, so the SQLite database there is
**ephemeral**. Data can disappear when the function is recycled. Move the data layer to a hosted
database (for example Postgres on Supabase) before going live.

## API overview

All responses are JSON. Errors look like `{"error": "...", "field": "..."}` with an HTTP status.

| Method | Path                                 | Who       | Description                                                  |
|--------|--------------------------------------|-----------|--------------------------------------------------------------|
| POST   | `/api/auth/register/<role>`          | public    | Create a donor, receiver or hospital account                 |
| POST   | `/api/auth/login`                    | public    | Log in (`role`, `email`, `password`)                         |
| POST   | `/api/auth/logout`                   | any       | End the session                                              |
| GET    | `/api/auth/me`                       | any       | Current user or `null`                                       |
| GET/PUT| `/api/donor/profile`                 | donor     | Read or update donor details                                 |
| PATCH  | `/api/donor/availability`            | donor     | Pause or resume matching (`is_available`)                    |
| GET    | `/api/donor/requests`                | donor     | Requests matched to this donor; contact only after accepting |
| PATCH  | `/api/donor/requests/<id>`           | donor     | Accept or decline (`status`)                                 |
| GET/PUT| `/api/receiver/profile`              | receiver  | Read or update receiver details                              |
| GET    | `/api/receiver/donors`               | receiver  | Available donors by distance (`blood_group` filter), no contact |
| GET    | `/api/receiver/hospitals`            | receiver  | Hospitals and blood banks by distance                        |
| POST   | `/api/receiver/requests`             | receiver  | Post a blood request (`blood_group`, `units`, `urgency`, `needed_by`, `notes`) |
| GET    | `/api/receiver/requests`             | receiver  | Own requests with each donor's response                      |
| PATCH  | `/api/receiver/requests/<id>`        | receiver  | Mark fulfilled or cancelled                                  |
| GET/PUT| `/api/hospital/profile`              | hospital  | Read or update facility details                              |
| GET    | `/api/hospital/donors`               | hospital  | Available donors by group (`blood_group`, `q`), no contact   |
| GET    | `/api/notifications`                 | any       | Latest notifications and unread count                        |
| POST   | `/api/notifications/read`            | any       | Mark all notifications as read                               |
| GET    | `/api/health`                        | public    | Liveness check                                               |

## Scope and deviations

Built from the LifeLink concept review and the blood-bank paper:

- Donor and receiver registration, request creation with group, quantity, urgency and date.
- Compatibility-based, distance-ranked matching with notifications to matched donors.
- Donor accept or decline, consent-gated contact sharing, request status tracking.
- Hospital and blood-bank listings for receivers, with address and facility type.
- Hospital donor directory with contact details hidden.

Not built, by design or for later:

- **Live blood stock.** The review lists it as future work. The hospital page shows *available donors*,
  not units of blood in a bank.
- **Admin role** for verifying donors and managing records (in the blood-bank paper).
- **Google Maps / Places** integration. The app uses OpenStreetMap-based tiles and Nominatim search.
- **Hosted AWS deployment** (EC2, RDS MySQL). The app uses SQLite, and SNS is behind a feature flag.
- **Text-message replies** such as "Y" or "N" from the donor. Donors answer in the app.
