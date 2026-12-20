# Winter Flat Finder

**Find a home that feels good in winter.** Flats in Gurgaon and Mumbai, ranked by smog, fog and rain, not just rent.

**[Try it live](https://we-make-dev.amplify.app)** · Built for WeMakeDevs × AWS Winter Hacks, December 2026

![The Winter Flat Finder home page](docs/hero.jpg)

## Why we built it

You can filter flats by price, size and area, but listings don't tell you what winter there is like. In our data, homes in Gurgaon average 42 foggy days a winter. Homes in Mumbai average 5. If you have asthma, commute early or are moving with family, that matters.

## What it does

You search by finishing a note:

> *Dear winter,*
> I'm looking for **a long-term rental** in **Mumbai**.
> I'd love **a metro and a park nearby, and I work near BKC**.
> It must have **a price under 1 lakh**.

- **I'd love** raises the match score of homes that fit better.
- **It must have** removes homes that don't fit.
- Leave a line empty and nothing is filtered on it.

Every home gets a **winter score** and a **match score**, a short reason it was picked, and a pin on the map. Open a home to see its air, fog and rain scores, and the nearest hospital, station and park.

![Search results with scores and a map](docs/results.jpg)

There are three kinds of search:

| Looking for | Scored on | Price used |
|---|---|---|
| A 1-month winter stay | Live forecast and the last 30 days | Estimated short-stay rent (monthly rent × 1.25) |
| A long-term rental | The last 3 winters, November to February | Monthly rent |
| A home to buy | The last 3 winters, November to February | Sale price |

## How the scores work

Both scores run from 0 to 100, and higher is better. They are worked out by plain code, not by AI.

- **Winter score:** 50% air quality (PM2.5), 30% fog, 20% rain. These shift when you mention your health, fog or rain.
- **Match score:** the things you mention count most and share the weight equally. Winter, hospital, station and park each keep a small 7% share if you don't mention them.

The exact formulas are in [API_CONTRACT.md](API_CONTRACT.md).

## How it's built

```mermaid
flowchart LR
  user([You]) --> amplify[AWS Amplify<br/>React website]
  user --> api[API Gateway]
  api --> lambda[AWS Lambda<br/>filter and score]
  lambda --> db[(DynamoDB<br/>100 homes)]
  lambda -. tried first .-> bedrock[Amazon Bedrock]
  lambda -. fallback .-> gemini[Gemini API]
  data[99acres, Open-Meteo,<br/>OpenStreetMap] --> pipeline[Python data pipeline<br/>run ahead of time] --> db
```

- **Website:** React, Vite, Tailwind CSS and Leaflet, hosted on AWS Amplify.
- **Backend:** one Python 3.13 Lambda function behind an API Gateway HTTP API, reading from DynamoDB.
- **Deployment:** AWS SAM and CloudFormation. IAM limits the function to reading one table, CloudWatch keeps the logs, and an EventBridge schedule keeps the function warm.
- **Data pipeline:** weather and nearby places are looked up ahead of time and stored with each home, so a search never waits for those services.
- **AI:** used to understand the text and write the short reasons. Amazon Bedrock is tried first, but it was blocked on our new AWS account during the hackathon, so Gemini answered instead. If both fail, built-in rules and templates take over and search still works.

## Run it on your computer

No AWS account or API key is needed. You need Node.js and Python 3.

```bash
git clone https://github.com/HiteshBajajft9/we-make-dev.git
cd we-make-dev/frontend
npm install
npm run dev
```

Open http://localhost:5173. This runs the website on sample data, without the backend.

To use the real backend code too, start it in a second terminal:

```bash
cd we-make-dev/backend
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
python src/local_server.py
```

Then create `frontend/.env.local` with these two lines and restart `npm run dev`:

```
VITE_USE_MOCK_API=false
VITE_API_BASE_URL=http://localhost:8787
```

Run the backend tests with `pytest -q` from the `backend` folder.

## What's in this repo

| Path | What it holds |
|---|---|
| [`frontend/`](frontend/README.md) | The website |
| [`backend/`](backend/README.md) | The search function, scoring and AWS setup |
| [`data-pipeline/`](data-pipeline/README.md) | Scripts that clean the listings, add weather and places, and fill DynamoDB |
| [`API_CONTRACT.md`](API_CONTRACT.md) | The search API and scoring formulas |
| [`AGENTS.md`](AGENTS.md) | Project rules and the database format |

## Good to know

- It's a prototype with 100 homes (50 per city, half to rent and half to buy). Prices are asking prices from a dataset, not a live feed.
- The live weather is updated by running the pipeline again, not automatically. It was last refreshed on 20 December 2026.
- Weather is measured per area, so homes close together get similar winter scores.
- Distances are straight lines, not travel routes.
- The numbers help you compare homes. They are not medical advice.

## Team

- **Hitesh Bajaj:** data pipeline, DynamoDB data, Gemini fallback and website redesign
- **Arnav:** website and backend
- **Priyanshu Srivastava:** backend

## Credits

- **Homes:** 99acres listings from a Kaggle dataset. Dealer names and contact details are not stored.
- **Weather and air quality:** [Open-Meteo](https://open-meteo.com/)
- **Map and places:** © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors
- **AI tools used while building:** Claude (code, the redesign, documents and the demo video), GitHub Copilot (code), and Gemini and ChatGPT (the illustrations)
