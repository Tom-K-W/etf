from __future__ import annotations

import logging
import os
from pathlib import Path

import requests

from constants import DISCLAIMER
from models import Evaluation, EvaluationRun


LOGGER = logging.getLogger(__name__)


def format_daily_message(run: EvaluationRun) -> str:
    lines = ["*ETFランキング*", ""]
    for index, evaluation in enumerate(sorted_by_score(run.evaluations), start=1):
        lines.extend(format_evaluation_block(index, evaluation))
        lines.append("--------------------")
    if run.notification_events:
        lines.append("*通知理由*")
        lines.extend(f"- {event}" for event in run.notification_events)
        lines.append("--------------------")
    if run.errors:
        lines.append("*エラー*")
        lines.extend(f"- {error}" for error in run.errors)
        lines.append("--------------------")
    lines.append(DISCLAIMER)
    return "\n".join(lines)


def format_weekly_message(run: EvaluationRun) -> str:
    lines = ["*週間レポート*", ""]
    for evaluation in sorted_by_score(run.evaluations):
        weekly = "N/A" if evaluation.indicators.weekly_return_pct is None else f"{evaluation.indicators.weekly_return_pct:+.1f}%"
        lines.extend(
            [
                f"*{evaluation.symbol}*",
                f"今週: {weekly}",
                f"評価: {evaluation.score.stars}",
                evaluation.status,
                "理由",
                *evaluation.reasons,
                "-----------------",
            ]
        )
    if run.errors:
        lines.append("*エラー*")
        lines.extend(f"- {error}" for error in run.errors)
        lines.append("-----------------")
    lines.append(DISCLAIMER)
    return "\n".join(lines)


def format_evaluation_block(index: int, evaluation: Evaluation) -> list[str]:
    lines = [
        f"{rank_label(index)} {evaluation.symbol}",
        evaluation.score.stars,
        f"{evaluation.score.total}点",
        "",
        "結論",
        evaluation.conclusion or evaluation.status,
        "理由",
        *evaluation.conclusion_reasons,
        "",
        "現在価格",
        format_price(evaluation.indicators.close),
        "----------------",
    ]
    for candidate in evaluation.entry_candidates:
        lines.extend(format_entry_candidate(candidate))
        lines.append("----------------")
    lines.extend(
        [
            "AIコメント",
            evaluation.ai_comment,
            "",
            "ルール判定",
            evaluation.status,
            "評価理由",
            *evaluation.reasons,
        ]
    )
    if evaluation.profit_loss_pct is not None:
        lines.append(f"損益率: {evaluation.profit_loss_pct:+.2f}%")
    if evaluation.warnings:
        lines.append("注意: " + " / ".join(evaluation.warnings))
    if evaluation.chart_path is not None:
        lines.append(f"チャート: {evaluation.chart_path}")
    return lines


def format_entry_candidate(candidate) -> list[str]:
    rr = candidate.risk_reward
    lines = [
        f"推奨{candidate.rank}",
        candidate.label,
        format_price(candidate.price),
        f"RR {rr.rr:.1f}",
        candidate.rating,
        f"Entry {format_price(rr.entry)} / Stop {format_price(rr.stop)} / Target {format_price(rr.target)}",
        f"Risk {rr.risk_pct:.0f}% / Reward {rr.reward_pct:.0f}%",
    ]
    if candidate.position_plan is not None:
        plan = candidate.position_plan
        lines.extend(
            [
                f"推奨投資額: {format_cash(plan.investment, plan.investment_currency)}",
                f"購入可能: {plan.quantity}株",
                f"余力: 約{format_cash(plan.remaining_cash, plan.investment_currency)}",
            ]
        )
    return lines


def format_price(value: float) -> str:
    return f"{value:,.2f}"


def format_cash(value: float, currency: str) -> str:
    if currency == "JPY":
        return f"{value:,.0f}円"
    return f"{value:,.2f} {currency}"


def sorted_by_score(evaluations: list[Evaluation]) -> list[Evaluation]:
    return sorted(evaluations, key=lambda item: item.score.total, reverse=True)


def rank_label(index: int) -> str:
    labels = ["①", "②", "③", "④", "⑤", "⑥", "⑦", "⑧", "⑨", "⑩"]
    if 1 <= index <= len(labels):
        return labels[index - 1]
    return f"{index}."


class SlackNotifier:
    def __init__(
        self,
        webhook_url: str | None,
        bot_token: str | None = None,
        channel_id: str | None = None,
    ) -> None:
        self.webhook_url = webhook_url
        self.bot_token = bot_token
        self.channel_id = channel_id

    @classmethod
    def from_env(cls) -> "SlackNotifier":
        return cls(
            webhook_url=os.getenv("SLACK_WEBHOOK_URL"),
            bot_token=os.getenv("SLACK_BOT_TOKEN"),
            channel_id=os.getenv("SLACK_CHANNEL_ID"),
        )

    def send_text(self, text: str) -> None:
        if not self.webhook_url:
            LOGGER.warning("SLACK_WEBHOOK_URL is not set. Message was not sent.")
            LOGGER.info("Slack message:\n%s", text)
            return
        LOGGER.info("Sending Slack webhook message")
        try:
            response = requests.post(self.webhook_url, json={"text": text}, timeout=20)
            response.raise_for_status()
        except requests.RequestException as exc:
            status = getattr(exc.response, "status_code", None)
            body = getattr(exc.response, "text", "")
            raise RuntimeError(f"Slack webhook failed. status={status}, body={body}") from exc

    def send_chart_files(self, chart_paths: list[Path]) -> None:
        if not self.bot_token or not self.channel_id:
            LOGGER.info("SLACK_BOT_TOKEN and SLACK_CHANNEL_ID are not set. Chart upload skipped.")
            return
        for chart_path in chart_paths:
            self.upload_file(chart_path)

    def upload_file(self, path: Path) -> None:
        LOGGER.info("Uploading chart to Slack: %s", path)
        with path.open("rb") as file:
            response = requests.post(
                "https://slack.com/api/files.upload",
                headers={"Authorization": f"Bearer {self.bot_token}"},
                data={"channels": self.channel_id, "title": path.name},
                files={"file": file},
                timeout=30,
            )
        try:
            response.raise_for_status()
        except requests.RequestException as exc:
            raise RuntimeError(f"Slack file upload failed. body={response.text}") from exc
        payload = response.json()
        if not payload.get("ok"):
            raise RuntimeError(f"Slack file upload failed. body={payload}")
