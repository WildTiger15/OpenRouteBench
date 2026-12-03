"""Turn the raw benchmark rows into a summary table and a chart.

Reads results/requests.csv (written by run_bench.py) and writes:
* results/results.csv   one row per model
* results/results.md    the same numbers as a readable table, plus notes
* results/chart.png     accuracy, median latency and cost side by side

What each number means:
* Tool call accuracy: share of prompts where the model made exactly the
  expected tool calls (see bench/matching.py). Only prompts the model itself
  answered count; a question that failed over to the backup does not.
* Latency: wall clock time for the whole question (every model call in the
  tool loop), as seen from the machine running the benchmark. Median is the
  typical case, p95 is the slow tail.
* Cost per 1,000 requests: the average cost of one question, as reported by
  OpenRouter, times 1,000.
* Error rate: questions where both the model and its backup failed.
* Failover rate: questions the model failed twice, sent to the backup model.

Usage (from the project root):
    python bench/score.py
"""

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # draw to a file, no window needed
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = ROOT / "results"
REQUESTS_FILE = RESULTS_DIR / "requests.csv"

LEVELS = ["easy", "medium", "tricky"]

# Chart colors: one series per panel, so a single hue; text in neutral inks.
BAR_COLOR = "#257de0"
TEXT_PRIMARY = "#191919"
TEXT_SECONDARY = "#666666"
GRID_COLOR = "#e6e6e6"


def score_model(rows):
    """Compute every summary number for one model's rows."""
    total = len(rows)
    errors = rows["error"].fillna("").astype(str).str.len() > 0
    failovers = rows["failover"].astype(str) == "True"
    own = rows[~errors & ~failovers]  # answered by the model itself
    correct = own["correct"].astype(str) == "True"

    summary = {
        "model": rows["model"].iloc[0],
        "prompts": total,
        "answered_by_model": len(own),
        "accuracy_pct": round(100 * correct.mean(), 1) if len(own) else None,
    }
    for level in LEVELS:
        level_rows = own["level"] == level
        level_correct = correct[level_rows]
        summary[f"accuracy_{level}_pct"] = (
            round(100 * level_correct.mean(), 1) if level_rows.any() else None
        )
    latency = own["latency_s"].astype(float)
    first = own["first_call_latency_s"].astype(float)
    summary.update(
        median_latency_s=round(latency.median(), 2),
        p95_latency_s=round(latency.quantile(0.95), 2),
        median_first_call_s=round(first.median(), 2),
        cost_per_1000_usd=round(1000 * own["cost_usd"].astype(float).mean(), 4),
        avg_tokens_in=round(own["tokens_in"].astype(float).mean()),
        avg_tokens_out=round(own["tokens_out"].astype(float).mean()),
        cut_off_count=int((own.get("cut_off", pd.Series(dtype=str)).astype(str) == "True").sum()),
        error_rate_pct=round(100 * errors.mean(), 1),
        failover_rate_pct=round(100 * failovers.mean(), 1),
        providers=", ".join(sorted({p for cell in own["providers"].dropna() for p in str(cell).split("|")})),
    )
    return summary


def write_markdown(summary, requests, path):
    """Write results.md: the main table, accuracy by level, and run notes."""
    run_dates = ", ".join(sorted(requests["run_date"].unique()))
    total_cost = requests["cost_usd"].astype(float).sum()
    prompt_count = requests["prompt_id"].nunique()

    lines = [
        "# OpenRouteBench results",
        "",
        f"Run: {run_dates}. {prompt_count} prompts per model, through OpenRouter. "
        f"Total cost of the run: ${total_cost:.4f}.",
        "",
        "| Model | Tool call accuracy | Median latency | p95 latency | Cost per 1,000 requests | Errors | Failovers |",
        "|---|---|---|---|---|---|---|",
    ]
    for _, m in summary.iterrows():
        lines.append(
            f"| {m['model']} | {m['accuracy_pct']}% | {m['median_latency_s']} s | {m['p95_latency_s']} s "
            f"| ${m['cost_per_1000_usd']:.2f} | {m['error_rate_pct']}% | {m['failover_rate_pct']}% |"
        )
    lines += [
        "",
        "## Accuracy by difficulty",
        "",
        "| Model | Easy | Medium | Tricky | Cut off before deciding | Avg tokens in | Avg tokens out | Providers seen |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for _, m in summary.iterrows():
        lines.append(
            f"| {m['model']} | {m['accuracy_easy_pct']}% | {m['accuracy_medium_pct']}% "
            f"| {m['accuracy_tricky_pct']}% | {m['cut_off_count']} | {m['avg_tokens_in']} | {m['avg_tokens_out']} | {m['providers']} |"
        )
    lines += [
        "",
        "![Results chart](chart.png)",
        "",
        "## How these were measured",
        "",
        "* Every model got the same system prompt, the same three tool schemas, temperature 0 "
        "and at most 1,000 output tokens per reply. Each model ran with its default settings on "
        "OpenRouter, including any built in reasoning.",
        "* Tool results were mocked with fixed data, so latency measures the model and the "
        "gateway, not the blockchain APIs.",
        "* Prompts ran in an interleaved order across models, one request at a time.",
        "* Latency is the time for the whole question (every model call in the tool loop), "
        "measured from one home internet connection. Cost is what OpenRouter reported charging.",
        "* Accuracy only counts questions the model answered itself. Errors and failovers are "
        "reported separately. A reply cut off by the 1,000 token cap before any tool call counts "
        "as wrong, even where no tool was expected, because the model never decided.",
        "* Mocked prices are realistic fixed values (for example USDC at $1), so a careful model "
        "is not punished for distrusting impossible data.",
        "* Per request data: [requests.csv](requests.csv). Matching rules: "
        "[bench/matching.py](../bench/matching.py).",
        "",
        f"Limits: {prompt_count} prompts is a small test set and one run per model, so a "
        "difference of a few points is within noise. Latency depends on the network and on "
        "which provider OpenRouter picked at that moment.",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")


def draw_chart(summary, path):
    """Three small panels sharing the model axis: accuracy, latency, cost."""
    panels = [
        ("accuracy_pct", "Tool call accuracy (%)", "{:.0f}%"),
        ("median_latency_s", "Median latency (s)", "{:.1f} s"),
        ("cost_per_1000_usd", "Cost per 1,000 requests ($)", "${:.2f}"),
    ]
    models = summary["model"].tolist()
    fig, axes = plt.subplots(1, 3, figsize=(12, 0.6 * len(models) + 1.6), sharey=True)

    for ax, (column, title, label_format) in zip(axes, panels):
        values = summary[column].astype(float).tolist()
        bars = ax.barh(models, values, color=BAR_COLOR, height=0.55)
        ax.set_title(title, loc="left", fontsize=11, color=TEXT_PRIMARY)
        ax.invert_yaxis()  # first model on top
        ax.grid(axis="x", color=GRID_COLOR, linewidth=0.8)
        ax.set_axisbelow(True)
        for side in ["top", "right", "left"]:
            ax.spines[side].set_visible(False)
        ax.spines["bottom"].set_color(GRID_COLOR)
        ax.tick_params(colors=TEXT_SECONDARY, length=0)
        # Room on the right for the value labels.
        ax.set_xlim(0, max(values) * 1.3 if max(values) > 0 else 1)
        if column == "accuracy_pct":
            ax.set_xlim(0, 125)
            ax.set_xticks([0, 25, 50, 75, 100])  # a percentage never goes past 100
        for bar, value in zip(bars, values):
            ax.text(bar.get_width(), bar.get_y() + bar.get_height() / 2, "  " + label_format.format(value),
                    va="center", fontsize=9, color=TEXT_PRIMARY)

    axes[0].tick_params(axis="y", labelsize=10, labelcolor=TEXT_PRIMARY)
    fig.tight_layout()
    fig.savefig(path, dpi=150, facecolor="white")
    plt.close(fig)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    requests = pd.read_csv(REQUESTS_FILE)
    # Keep the order models were run in.
    model_order = list(dict.fromkeys(requests["model"]))
    summary = pd.DataFrame([score_model(requests[requests["model"] == m]) for m in model_order])

    summary.to_csv(RESULTS_DIR / "results.csv", index=False)
    write_markdown(summary, requests, RESULTS_DIR / "results.md")
    draw_chart(summary, RESULTS_DIR / "chart.png")

    columns = ["model", "accuracy_pct", "median_latency_s", "p95_latency_s",
               "cost_per_1000_usd", "error_rate_pct", "failover_rate_pct"]
    print(summary[columns].to_string(index=False))
    print(f"\nWrote results.csv, results.md and chart.png to {RESULTS_DIR}")


if __name__ == "__main__":
    main()
