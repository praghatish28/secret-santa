# MerryMatch — Secret Santa

A full-stack Secret Santa party app built with **Next.js + TypeScript**, **FastAPI**, and **PostgreSQL**.

## Features

- Google sign-in using OpenID Connect Authorization Code flow with PKCE, state and nonce checks.
- Create and manage Secret Santa parties.
- Admin-generated invitation links with hashed tokens and expiry.
- Friends join a party after signing in.
- Flexible suggested gift budget (guideline, not a spending cap).
- Private personal wishlists with optional description, estimated price, priority and product URL.
- Only the party admin can initiate the draw.
- Random derangement ensures nobody is assigned themselves.
- Each participant can see only their own recipient and that recipient's wishlist after the draw.
- Docker Compose setup for the frontend, API and database.

## Project structure

```text
.
├── docker-compose.yml
├── .env.example
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── app/
│   │   ├── config.py
│   │   ├── db.py
│   │   ├── draw.py
│   │   ├── main.py
│   │   ├── models.py
│   │   ├── oauth.py
│   │   ├── schemas.py
│   │   └── security.py
│   └── tests/
└── frontend/
    ├── Dockerfile
    ├── package.json
    ├── next.config.ts
    └── app/
        ├── join/[token]/
        ├── party/[id]/
        ├── party/new/
        └── ...
```

## Prerequisites

- Docker Desktop (with Docker Compose)
- A Google Cloud project and OAuth 2.0 Web application credentials

## Google OAuth setup

1. Open the Google Cloud Console and select or create a project.
2. Configure the OAuth consent screen.
3. Create an OAuth Client ID of type **Web application**.
4. Add this Authorized redirect URI:
   `http://localhost:8000/api/v1/auth/google/callback`
5. Copy the Client ID and Client Secret into the environment file below.

For local testing, add the Google accounts you intend to use as test users if the consent screen is in testing mode.

## Run locally with Docker

From the repository root:

```bash
cp .env.example .env
```

Edit `.env` and set:

```dotenv
GOOGLE_CLIENT_ID=your-google-client-id
GOOGLE_CLIENT_SECRET=your-google-client-secret
GOOGLE_REDIRECT_URI=http://localhost:8000/api/v1/auth/google/callback
FRONTEND_URL=http://localhost:3000
COOKIE_SECURE=false
```

Start the stack:

```bash
docker compose up --build
```

Open:

- Frontend: http://localhost:3000
- API health: http://localhost:8000/health
- Interactive API docs: http://localhost:8000/docs

Stop the stack with `docker compose down`. To also remove the local PostgreSQL data volume, use `docker compose down -v` (this permanently deletes local app data).

## Typical flow

1. Sign in with Google.
2. Create a party and set the date, suggested budget, currency and wishlist size.
3. Generate an invitation link and share it with friends.
4. Participants sign in and join from their invitation.
5. Each participant adds their own wishlist items.
6. The admin starts the draw once at least two people have joined.
7. Each participant opens the party and reveals only their own assigned recipient.

## Tests

Two suites, both run automatically every morning at 06:00 IST by `.github/workflows/regression.yml`
(also on demand from the Actions tab → **Daily regression** → **Run workflow**).

| Suite | Where | What it covers |
|---|---|---|
| Backend API (pytest) | `backend/tests/` | `test_draw` (loop algorithm), `test_api_auth` (sessions, profile, Google OAuth), `test_api_email_auth` (email codes), `test_api_parties` (parties, invites, joining), `test_api_wishlist`, `test_api_draw` (draw, reveal, reshuffle, reopen, emails) |
| UI end-to-end (Playwright) | `e2e/tests/` | `01-auth`, `02-profile`, `03-party`, `04-wishlist`, `05-draw`: real browser against the full Docker stack, reading login codes and notifications from Mailpit |

**Backend tests** need a throwaway PostgreSQL database (it is wiped between tests):

```bash
cd backend
pip install -r requirements.txt
TEST_DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/merrymatch_test PYTHONPATH=. pytest
```

Without `TEST_DATABASE_URL` only the pure unit tests run; the API tests are skipped.

**UI tests** need the stack running (`docker compose up -d --build`) and Node 22:

```bash
cd e2e
npm ci
npx playwright install chromium
npx playwright test          # npx playwright show-report  to view results
```

No Node installed? Run them in the Playwright image on the compose network instead
(`scripts/local-proxy.mjs` forwards localhost:3000/8000/8025 to the services):

```bash
docker run --rm --network secret-santa_default -v "$PWD/e2e:/e2e" -w /e2e \
  mcr.microsoft.com/playwright:v1.49.1-noble \
  bash -c "npm ci && (node scripts/local-proxy.mjs &) && sleep 1 && npx playwright test"
```

## Security and production notes

- Google passwords are never collected by this application.
- Google ID tokens are verified server-side; OAuth uses state, nonce and PKCE.
- Opaque session and invitation tokens are stored as SHA-256 hashes.
- Session cookies are HttpOnly and SameSite=Lax; set `COOKIE_SECURE=true` behind HTTPS.
- Mutating browser requests require the configured frontend Origin.
- Party membership and admin authorization are checked server-side.
- The assignment endpoints scope queries to the signed-in giver; the full draw is never returned to the browser.
- The suggested budget is not enforced as a gift-price limit.

**This is an initial working-code starter, not a production security certification.** The Docker stack and live Google OAuth still need to be run and verified in your environment. Before public launch, add and test Alembic migrations, a production secret-management strategy, HTTPS and secure cookie configuration, robust CSRF protections appropriate to your deployment, rate limiting across replicas, invitation revocation/usage limits, monitoring, backups, dependency scanning, and a privacy/data-retention policy. Replace the sample PostgreSQL password in `docker-compose.yml` before deployment.
