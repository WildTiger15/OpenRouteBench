"""The OpenRouteBench website: the results and a small live demo, in one FastAPI app.

    GET  /              the one page site (web/static/index.html)
    GET  /api/results   the benchmark results from results/results.csv, as JSON
    GET  /results/...   the chart and the result files
    GET  /ask           the allowed models and limits (the page uses this)
    POST /ask           { question, address?, model }  ->  answer, tool calls, latency, cost
    GET  /healthz       for Render's health check

Run locally from the project root:
    uvicorn web.app:app --reload     then open http://localhost:8000

The API key is read from the server's environment and never sent to the browser.
"""

import csv
import logging
import sys
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parent.parent
# The agent and tools live in python/, the limits next to this file.
sys.path.insert(0, str(ROOT / "python"))
sys.path.insert(0, str(ROOT / "web"))

import agent  # noqa: E402
import config  # noqa: E402
import limits  # noqa: E402

STATIC = ROOT / "web" / "static"
RESULTS = ROOT / "results"

log = logging.getLogger("openroutebench")
app = FastAPI(title="OpenRouteBench", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=STATIC), name="static")
app.mount("/results", StaticFiles(directory=RESULTS), name="results")

NO_STORE = {"cache-control": "no-store"}


class Question(BaseModel):
    question: str = ""
    address: str = ""
    model: str = ""


@app.api_route("/", methods=["GET", "HEAD"])
def home():
    return FileResponse(STATIC / "index.html")


@app.api_route("/healthz", methods=["GET", "HEAD"])
def health():
    return {"ok": True}


@app.get("/api/results")
def results():
    """The benchmark table, read from the committed results file."""
    with open(RESULTS / "results.csv", newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    with open(RESULTS / "requests.csv", newline="", encoding="utf-8") as file:
        first = next(csv.DictReader(file), {})
    return {"run_date": first.get("run_date", ""), "models": rows}


@app.get("/ask")
def ask_settings():
    return JSONResponse({
        "models": limits.ALLOWED_MODELS,
        "questionsPerHour": limits.QUESTIONS_PER_HOUR,
        "maxQuestionLength": limits.MAX_QUESTION_LENGTH,
    }, headers=NO_STORE)


def visitor_ip(request: Request):
    """The visitor's IP address. Render's proxy puts it first in X-Forwarded-For."""
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


# A plain `def` (not async): FastAPI runs it in a worker thread, so one slow
# model call does not block other visitors.
@app.post("/ask")
def ask(body: Question, request: Request):
    if not config.API_KEY:
        return error("The demo is not set up yet: LLM_API_KEY is missing on the server.", 500)

    try:
        question, address, model = limits.check_input(body.question, body.address, body.model)
        limits.check_rate_limit(visitor_ip(request))
        limits.check_daily_budget(config.API_KEY)
    except limits.LimitError as limit:
        return error(str(limit), limit.status)

    if address:
        question = f"{question}\nWallet address: {address}"
    try:
        result = agent.ask(question, model)
    except Exception:  # the model or a data source failed: log it, keep details private
        log.exception("demo question failed")
        return error("The model or a data source failed. Please try again.", 502)

    return JSONResponse({
        "model": model,
        "answer": result["answer"],
        "toolCalls": result["tool_calls"],
        "latencyMs": result["latency_ms"],
        "tokensIn": result["tokens_in"],
        "tokensOut": result["tokens_out"],
        "costUsd": result["cost_usd"],
    }, headers=NO_STORE)


def error(message, status):
    return JSONResponse({"error": message}, status_code=status, headers=NO_STORE)
