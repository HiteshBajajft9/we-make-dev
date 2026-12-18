# Winter Livability & Flat Finder

WeMakeDevs × AWS Winter Hacks. Read [AGENTS.md](AGENTS.md) (rules + DynamoDB contract),
[TEAM_GUIDE.md](TEAM_GUIDE.md) (pitch + split) and [API_CONTRACT.md](API_CONTRACT.md) (HTTP API) first.

## Layout & ownership

| Folder | Owner | What lives here |
|---|---|---|
| [`data-pipeline/`](data-pipeline/README.md) | Person A | Clean Kaggle CSV → enrich (Overpass hospitals, Open-Meteo winter) → seed DynamoDB `WinterListings` |
| [`backend/`](backend/README.md) | Person B | Lambda + API Gateway (SAM): constraint parser (Bedrock), strict filter + scoring, trade-off summaries |
| [`frontend/`](frontend/README.md) | Person C | React + Vite + Tailwind + Leaflet, deployed on Amplify |

Stay inside your folder. Shared contracts (AGENTS.md §3, API_CONTRACT.md) change only with team agreement.

## Getting started

The repo is private: ask the owner to add you as a collaborator on GitHub first.

### 1. Clone

```bash
git clone git@github.com:HiteshBajajft9/we-make-dev.git
```

(No SSH key on GitHub? Use `git clone https://github.com/HiteshBajajft9/we-make-dev.git` and sign in when asked.)

### 2. Run the UI right now (no AWS needed)

```bash
cd we-make-dev/frontend
npm install
npm run dev
```

Open http://localhost:5173. `VITE_USE_MOCK_API` defaults to `true`, so the UI runs on mock data in `frontend/src/mocks/` (a purple **Mock API** badge shows in the header).

### 3. Daily workflow (avoid merge conflicts)

```bash
git pull --rebase origin main      # start of every session
# ...work only inside your own folder...
git add <your-folder>
git commit -m "frontend: describe the change"
git pull --rebase origin main
git push origin main
```

## Run frontend against the local backend

```bash
cd backend && python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements-dev.txt
python src/local_server.py            # http://localhost:8787, uses fixtures + rule-based parser
```

Then in `frontend/.env.local`:

```
VITE_USE_MOCK_API=false
VITE_API_BASE_URL=http://localhost:8787
```

## Mock data

* **Real data:** `data-pipeline/data/processed/enriched_listings.json`: 100 real 99acres listings (Gurgaon + Mumbai, rent + buy) enriched with hospitals and winter data, in the current AGENTS.md §3A contract. Committed, so you can use it without running the pipeline.
* **Old mocks:** `backend/src/fixtures/listings.json` (`LISTINGS_SOURCE=local`) and `frontend/src/mocks/listings.json` (`VITE_USE_MOCK_API=true`) still hold 14 made-up Delhi-NCR / Bangalore listings in the **old** contract. Their owners should switch them to the real file.
