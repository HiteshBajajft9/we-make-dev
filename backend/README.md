# backend (Person B)

Python Lambda behind API Gateway (HTTP API), deployed with AWS SAM. Contract: [`../API_CONTRACT.md`](../API_CONTRACT.md).

```
src/
  handler.py            Lambda entry: GET /health, POST /search, CORS
  constraint_parser.py  free text -> constraints; CLARIFY (max 1 round) vs READY
  prompts.py            Bedrock prompts + JSON schemas (structured outputs)
  llm.py                Claude on Amazon Bedrock (Anthropic SDK), Gemini API as fallback
  scoring.py            strict filters + winter/match scores
  tradeoff.py           1-line trade-off summary per result
  repository.py         DynamoDB WinterListings query (or local fixture)
  local_server.py       stdlib HTTP server wrapping the handler on :8787
  fixtures/listings.json
tests/                  pytest, runs fully offline
template.yaml           SAM: Lambda + HTTP API + IAM (DynamoDB read, Bedrock)
```

## Local dev (no AWS needed)

```bash
cd backend
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
pytest -q
python src/local_server.py          # http://localhost:8787
curl -s localhost:8787/search -H 'content-type: application/json' \
  -d '{"mode":"short_term","city":"Delhi-NCR","about":"asthmatic intern","strict":"under 20k, hospital nearby","flexible":"","use_smart_defaults":true}'
```

Switches (env vars, see `.env.example` and `src/config.py`):

| Var | Default | Meaning |
|---|---|---|
| `LISTINGS_SOURCE` | `local` | `dynamodb` reads the real `WinterListings` table |
| `LLM_PROVIDER` | `rules` | `bedrock` uses Claude; on any error it tries Gemini (if `GEMINI_API_KEY` is set), then `rules`, so the demo never breaks |
| `GEMINI_API_KEY` | empty | Free-tier key for the fallback. Pass it as the `GeminiApiKey` deploy parameter; never commit it |
| `BEDROCK_MODEL_ID` | `anthropic.claude-opus-5-5` | Model must be enabled in the Bedrock console for `BEDROCK_REGION` |

With real AWS locally: `LISTINGS_SOURCE=dynamodb LLM_PROVIDER=bedrock python src/local_server.py`.

## Deploy

```bash
sam build && sam deploy --guided     # stack name e.g. winter-flat-finder; copy the ApiUrl output
```

Give `ApiUrl` to the frontend as `VITE_API_BASE_URL`, then set `AllowedOrigin` to the Amplify URL.
