"""Safety rules for the public demo, so strangers cannot drain the API key.

1. Only a short list of cheap models is allowed.
2. Each visitor (by IP address) gets a few questions per hour.
3. The whole demo stops for the day once the key has spent DAILY_BUDGET_USD.
4. Inputs are checked and kept short before any model is called.

The API key itself never leaves the server: the browser only talks to /ask.
"""

import os
import time

import httpx

import tools

# Cheap models from the benchmark. Override with DEMO_MODELS="a,b,c".
ALLOWED_MODELS = os.getenv(
    "DEMO_MODELS", "deepseek/deepseek-v4-flash,z-ai/glm-5.3,qwen/qwen3.6-plus"
).split(",")

QUESTIONS_PER_HOUR = int(os.getenv("QUESTIONS_PER_HOUR", "5"))
DAILY_BUDGET_USD = float(os.getenv("DAILY_BUDGET_USD", "0.5"))
MAX_QUESTION_LENGTH = 300

HOUR_SECONDS = 60 * 60
BUDGET_CHECK_SECONDS = 15


class LimitError(Exception):
    """A limit was hit or the input was bad. `status` is the HTTP status to return."""

    def __init__(self, message, status):
        super().__init__(message)
        self.status = status


# ---- 1 and 4: check what the visitor sent ----

def check_input(question, address, model):
    """Return the cleaned question, address and model, or raise LimitError."""
    if model not in ALLOWED_MODELS:
        raise LimitError(f"Please pick one of: {', '.join(ALLOWED_MODELS)}.", 400)
    question = (question or "").strip()
    if not question:
        raise LimitError("Please type a question.", 400)
    if len(question) > MAX_QUESTION_LENGTH:
        raise LimitError(f"Please keep the question under {MAX_QUESTION_LENGTH} characters.", 400)

    clean_address = ""
    if address and address.strip():
        try:
            clean_address = tools.check_address(address)
        except tools.ToolError as error:
            raise LimitError(str(error), 400) from error
    return question, clean_address, model


# ---- 2: questions per hour per visitor ----
# Kept in memory: simple, and fine for one small server. A restart forgets
# everyone, which is why the daily budget below is the hard stop.

_recent_questions = {}


def check_rate_limit(ip, now=None):
    now = time.time() if now is None else now
    times = [t for t in _recent_questions.get(ip, []) if now - t < HOUR_SECONDS]
    if len(times) >= QUESTIONS_PER_HOUR:
        minutes = int((HOUR_SECONDS - (now - times[0])) // 60) + 1
        raise LimitError(
            f"You have used your {QUESTIONS_PER_HOUR} questions for this hour. "
            f"Try again in {minutes} minutes.",
            429,
        )
    times.append(now)
    _recent_questions[ip] = times


def reset_rate_limits():
    """For tests: forget every visitor."""
    _recent_questions.clear()


# ---- 3: daily spend cap, read from OpenRouter itself ----

_budget_cache = {"checked_at": None, "spent_today": 0.0}


def fetch_spent_today(api_key):
    """What this key has spent today (UTC), as OpenRouter reports it."""
    response = httpx.get(
        "https://openrouter.ai/api/v1/key",
        headers={"Authorization": f"Bearer {api_key}"},
        timeout=5,
    )
    response.raise_for_status()
    return float(response.json()["data"].get("usage_daily") or 0)


def check_daily_budget(api_key, now=None, fetch=fetch_spent_today):
    now = time.time() if now is None else now
    # Ask at most every 15 seconds, to keep each question fast.
    checked_at = _budget_cache["checked_at"]
    if checked_at is None or now - checked_at > BUDGET_CHECK_SECONDS:
        try:
            _budget_cache["spent_today"] = fetch(api_key)
        except (httpx.HTTPError, KeyError, ValueError) as error:
            raise LimitError("The demo cannot check its budget right now. Please try later.", 503) from error
        _budget_cache["checked_at"] = now
    if _budget_cache["spent_today"] >= DAILY_BUDGET_USD:
        raise LimitError(
            "The demo has used today's budget. It resets at midnight UTC. "
            "You can run the same agent yourself from the GitHub repo.",
            503,
        )


def reset_budget_cache():
    """For tests: forget the last budget check."""
    _budget_cache.update(checked_at=None, spent_today=0.0)
