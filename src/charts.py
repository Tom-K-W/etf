from __future__ import annotations

import logging
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", str(Path(".runtime/matplotlib").resolve()))
Path(os.environ["MPLCONFIGDIR"]).mkdir(parents=True, exist_ok=True)

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from constants import STOP_LOSS_PCT, TAKE_PROFIT_PCT
from engine.indicators import with_indicators
from models import Evaluation


LOGGER = logging.getLogger(__name__)


def generate_chart(evaluation: Evaluation, chart_dir: Path) -> Path:
    chart_dir.mkdir(parents=True, exist_ok=True)
    data = with_indicators(evaluation.raw_data).tail(120)
    output_path = chart_dir / f"{evaluation.symbol}.png"

    fig, ax = plt.subplots(figsize=(12, 6))
    ax.plot(data.index, data["Close"], label="Close", linewidth=1.6)
    ax.plot(data.index, data["MA20"], label="20MA", linewidth=1.2)
    ax.plot(data.index, data["MA100"], label="100MA", linewidth=1.2)
    ax.axhline(evaluation.indicators.close, color="#111111", linestyle="-", linewidth=0.9, alpha=0.7, label="Current")

    candidate_colors = ["#1976d2", "#7b1fa2", "#f57c00"]
    for candidate, color in zip(evaluation.entry_candidates, candidate_colors):
        ax.axhline(
            candidate.price,
            color=color,
            linestyle="--",
            linewidth=1,
            label=f"Entry {candidate.rank}",
        )

    if evaluation.entry_price is not None:
        entry_price = evaluation.entry_price
        take_profit = entry_price * (1 + TAKE_PROFIT_PCT / 100)
        stop_loss = entry_price * (1 + STOP_LOSS_PCT / 100)
        ax.axhline(entry_price, color="#555555", linestyle="--", linewidth=1, label="Entry")
        ax.axhline(take_profit, color="#2e7d32", linestyle=":", linewidth=1, label="Take profit")
        ax.axhline(stop_loss, color="#c62828", linestyle=":", linewidth=1, label="Stop loss")
    elif evaluation.entry_candidates:
        primary = evaluation.entry_candidates[0].risk_reward
        ax.axhline(primary.target, color="#2e7d32", linestyle=":", linewidth=1, label="Target")
        ax.axhline(primary.stop, color="#c62828", linestyle=":", linewidth=1, label="Stop")

    ax.set_title(f"{evaluation.symbol} score {evaluation.score.total}pt")
    ax.set_xlabel("Date")
    ax.set_ylabel("Price")
    ax.grid(True, alpha=0.25)
    ax.legend(loc="best")
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
    LOGGER.info("Generated chart: %s", output_path)
    return output_path
