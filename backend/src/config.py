"""Runtime config from environment variables (set in template.yaml for Lambda)."""
import os

# "local" reads fixtures/listings.json; "dynamodb" queries the WinterListings table.
LISTINGS_SOURCE = os.environ.get("LISTINGS_SOURCE", "local")
TABLE_NAME = os.environ.get("TABLE_NAME", "WinterListings")
AWS_REGION = os.environ.get("AWS_REGION", "ap-south-1")

# "rules" = regex parser + template summaries (no AWS needed). "bedrock" = Claude on Amazon Bedrock,
# then Gemini if GEMINI_API_KEY is set, then rules, so the demo never hard-breaks.
LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "rules")
BEDROCK_MODEL_ID = os.environ.get("BEDROCK_MODEL_ID", "anthropic.claude-opus-5-5")
BEDROCK_REGION = os.environ.get("BEDROCK_REGION", "us-east-1")
BEDROCK_COOLDOWN_SECONDS = 300  # after a Bedrock error, skip it for this long

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()  # empty = no Gemini fallback
GEMINI_MODEL_ID = os.environ.get("GEMINI_MODEL_ID", "gemini-3.5-flash-lite")
GEMINI_TIMEOUT_SECONDS = 6

AI_SUMMARY_COUNT = 8  # top homes of each sort order that get an AI sentence; the rest use the template
ALLOWED_ORIGIN = os.environ.get("ALLOWED_ORIGIN", "*")
