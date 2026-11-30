# Bookmoth

> **Find any free book. Legally.**

Bookmoth is a clean, minimal aggregator for legal, public-domain, open-access, and openly licensed books, comics, textbooks, and research papers — with one-click in-app downloads via a secure streaming proxy.

---

## Legal Commitment

- **Only legal sources**: public-domain, open-access, Creative Commons, or officially free editions.
- **Zero piracy / shadow libraries**: no unauthorized mirrors or scraped paywalled platforms.
- **No login bypasses**: sources requiring free registration (e.g., Digital Comic Museum) show a **"Free account required"** badge and **"Get it on source"** link-out.
- **Outbound-only web novels & courses**: Royal Road, Wattpad, Wuxiaworld, Webnovel, and Khan Academy are never scraped or downloaded and are displayed strictly as outbound links.
- **Transparent attribution**: every card displays source name, license label, and attribution.

---

## Architecture & Project Structure

```text
BookMoth/
├── backend/                     # Django 5 + DRF + streaming download proxy
│   ├── bookmoth_backend/        # Settings, URLs, WSGI/ASGI
│   ├── catalog/                 # Providers, ranking, autocorrect, curated DB, tests
│   │   ├── data/curated_seed.json
│   │   ├── management/commands/seed_curated.py
│   │   ├── providers/           # Standard Ebooks, Gutendex, IA, OL, arXiv, PMC, DOAJ, DOAB, Curated, WebNovels
│   │   ├── ranking.py
│   │   ├── services.py
│   │   └── suggestions.py
│   ├── downloads/               # SSRF-safe streaming download proxy
│   ├── accounts/
│   ├── library/
│   ├── build.sh                 # Render build script
│   ├── pytest.ini
│   ├── requirements.txt
│   └── .env.example
├── frontend/                    # React + Vite + Tailwind CSS v4
│   ├── public/favicon.svg
│   ├── src/
│   │   ├── api/client.js
│   │   ├── components/
│   │   ├── hooks/
│   │   ├── pages/
│   │   ├── styles/index.css
│   │   └── test/
│   ├── vercel.json              # Vercel SPA rewrites
│   └── .env.example
├── render.yaml                  # Render Blueprint (bookmoth-api + bookmoth-db)
└── README.md
```

---

## Local Development

### 1. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_curated
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

### 2. Frontend

```powershell
cd frontend
Copy-Item .env.example .env
npm install
npm run dev
```

Open `http://localhost:5173`. (If port `8000` is occupied locally, run Django on `8010` and set `$env:VITE_API_PROXY_TARGET="http://127.0.0.1:8010"` before `npm run dev`.)

### 3. Automated Tests

```powershell
# Backend (pytest)
cd backend
.\.venv\Scripts\pytest.exe

# Frontend (Vitest + Testing Library)
cd frontend
npm test
```

---

## Environment Variables

### Backend (`backend/.env`)

| Variable | Description | Example |
| --- | --- | --- |
| `SECRET_KEY` | Django secret key (strong random string in prod) | `change-me` |
| `DEBUG` | `True` locally, `False` in production | `False` |
| `ALLOWED_HOSTS` | Comma-separated hostnames | `.onrender.com,localhost` |
| `DATABASE_URL` | PostgreSQL URL in prod (blank = SQLite locally) | `postgresql://...` |
| `CORS_ALLOWED_ORIGINS` | Comma-separated frontend origins | `https://bookmoth.vercel.app` |
| `CONTACT_EMAIL` | Contact email included in polite `Bookmoth/1.0` User-Agent | `legal@bookmoth.example` |
| `REDIS_URL` | Optional Redis cache URL (defaults to LocMem locally) | `redis://...` |

### Frontend (`frontend/.env`)

| Variable | Description | Example |
| --- | --- | --- |
| `VITE_API_BASE_URL` | Render backend base URL in prod (blank locally for Vite proxy) | `https://bookmoth-api.onrender.com` |

---

## Deployment Guide (Render + Vercel)

### Step 1: Push to GitHub

```powershell
git remote add origin https://github.com/<your-username>/bookmoth.git
git push -u origin main
```

### Step 2: Deploy Backend on Render Free Tier (`bookmoth-api`)

1. Sign in to [Render](https://dashboard.render.com/) and click **New +** → **Blueprint** → select your `bookmoth` GitHub repo → **Apply**.
   - Free-tier notes: `render.yaml` deploys `bookmoth-api` (`plan: free`, 512 MB RAM, `--workers 1 --threads 4`) without creating a duplicate Render free PostgreSQL database (Render allows only 1 active free DB per account).
   - With `DATABASE_URL` left blank, `./build.sh` migrates and seeds `CuratedResource` cleanly so the app works immediately. For persistent cloud PostgreSQL at \$0, create a free DB on [Neon](https://neon.tech/) or [Supabase](https://supabase.com/) (or reuse your existing Render Postgres DB) and paste its URL into `DATABASE_URL` in Render → **Environment**.
2. If configuring manually without Blueprint:
   - **Name**: `bookmoth-api`
   - **Root Directory**: `backend`
   - **Build Command**: `./build.sh`
   - **Start Command**: `gunicorn bookmoth_backend.wsgi:application --bind 0.0.0.0:$PORT --workers 1 --threads 4 --timeout 120`
4. Create a Render **PostgreSQL** database (`bookmoth-db`) and link its `Internal Database URL` as `DATABASE_URL`.
5. Set environment variables on `bookmoth-api`:
   - `SECRET_KEY` (generate random)
   - `DEBUG` = `False`
   - `ALLOWED_HOSTS` = `bookmoth-api.onrender.com` (your Render domain)
   - `CORS_ALLOWED_ORIGINS` = `https://bookmoth.vercel.app` (your Vercel domain)
   - `CONTACT_EMAIL` = your real contact email
6. Deploy and verify `https://<your-render-url>/api/health/` returns `{"status": "ok", ...}`.

### Step 3: Deploy Frontend on Vercel (`bookmoth`)

1. Sign in to [Vercel](https://vercel.com/new) and click **Add New…** → **Project**.
2. Import your GitHub `bookmoth` repository.
3. Set **Root Directory** to `frontend`.
4. Confirm **Framework Preset**: `Vite`, **Build Command**: `npm run build`, **Output Directory**: `dist`.
5. Add Environment Variable:
   - `VITE_API_BASE_URL` = `https://<your-render-url>` (no trailing slash)
6. Click **Deploy**. (`frontend/vercel.json` handles React Router SPA rewrites automatically.)
7. Copy your live Vercel URL (`https://bookmoth.vercel.app`) back into Render's `CORS_ALLOWED_ORIGINS` if your Vercel domain differs, then redeploy `bookmoth-api` if needed.
