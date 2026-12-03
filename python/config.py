"""Gateway settings, read from environment variables (or a .env file).

To switch gateways or models you only change these three values.
Nothing here is hard coded except safe defaults.
"""

import os

from dotenv import load_dotenv

# Load .env from the project root if it exists. Real environment variables win.
load_dotenv()

# Default gateway: OpenRouter. Any OpenAI compatible base URL works.
BASE_URL = os.getenv("LLM_BASE_URL", "https://openrouter.ai/api/v1")

# A cheap open weight model with tool support, used when LLM_MODEL is not set.
MODEL = os.getenv("LLM_MODEL", "deepseek/deepseek-v4-flash")

# The key has no default on purpose: it must come from your environment.
API_KEY = os.getenv("LLM_API_KEY")


def require_api_key():
    """Stop with a clear message if no API key is configured."""
    if not API_KEY:
        raise SystemExit(
            "LLM_API_KEY is not set. Copy .env.example to .env and add your key."
        )
    return API_KEY
