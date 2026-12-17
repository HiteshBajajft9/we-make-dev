"""Runtime config from environment variables (set in template.yaml for Lambda)."""
import os

# "local" reads fixtures/listings.json; "dynamodb" queries the WinterListings table.
LISTINGS_SOURCE = os.environ.get("LISTINGS_SOURCE", "local")
TABLE_NAME = os.environ.get("TABLE_NAME", "WinterListings")
AWS_REGION = os.environ.get("AWS_REGION", "ap-south-1")

# "rules" = regex parser + template summaries (no AWS needed). "bedrock" = Claude on Amazon Bedrock,
# falling back to rules if the call fails, so the demo never hard-breaks.
LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "rules")
BEDROCK_MODEL_ID = os.environ.get("BEDROCK_MODEL_ID", "anthropic.claude-opus-5-5")
BEDROCK_REGION = os.environ.get("BEDROCK_REGION", "us-east-1")

MAX_RESULTS = 10
ALLOWED_ORIGIN = os.environ.get("ALLOWED_ORIGIN", "*")
