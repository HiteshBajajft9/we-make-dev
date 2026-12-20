# frontend (Person C)

React + Vite + Tailwind v4 + Leaflet (OpenStreetMap tiles, no API key). Deployed on AWS Amplify.

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173, mock data by default
```

## Mock vs real API

| `VITE_USE_MOCK_API` | Behaviour |
|---|---|
| unset / `true` | `src/mocks/mockApi.js` fakes `POST /search` from `src/mocks/listings.json`. A purple **Mock API** badge shows in the header. |
| `false` | `fetch(VITE_API_BASE_URL + '/search')` |

Put overrides in `.env.local` (gitignored), e.g. to hit the local backend:

```
VITE_USE_MOCK_API=false
VITE_API_BASE_URL=http://localhost:8787
```

All network access goes through `src/api/client.js`; components never call `fetch` directly.

## Files

```
src/
  App.jsx                    page state: form -> results
  config.js                  USE_MOCK_API, API_BASE_URL, cities, modes
  api/client.js              searchFlats(request)
  mocks/mockApi.js           fake backend (mirrors backend rules + scoring)
  mocks/listings.json        14 contract-shaped listings
  components/
    StayForm.jsx             the search, written as a sentence to fill in
    Choice.jsx               dropdown used inside that sentence
    ResultsList.jsx          sorting (winter score / match %), two cards per row
    ListingCard.jsx          basics + only what the user mentioned
    HouseDetails.jsx         all details of one home, in a panel on the left
    HouseParts.jsx           icons, score bars and badges shared by the two above
    CityWinters.jsx          winter averages for each city
    LoadingHomes.jsx         card outlines while a search runs
    Hero.jsx, Footer.jsx     first section and footer (pictures in public/)
    MapView.jsx              Leaflet map, markers coloured by winter score
  lib/format.js              ₹ formatting, score colours
```

## Deploy (Amplify)

Connect the repo in the Amplify console; the root `amplify.yml` builds `frontend/` (monorepo app root). Set env vars
`VITE_USE_MOCK_API=false` and `VITE_API_BASE_URL=<ApiUrl from backend sam deploy>`.
