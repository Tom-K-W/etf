from __future__ import annotations

import logging
import os
from dataclasses import replace
from datetime import datetime
from zoneinfo import ZoneInfo

from charts import generate_chart
from config import load_config
from data import fetch_daily_data
from engine.evaluator import evaluate_symbol
from engine.notifier import SlackNotifier, format_daily_message, format_weekly_message
from models import Evaluation, EvaluationRun
from state import decide_notification, load_state, save_state


LOGGER = logging.getLogger(__name__)


def run() -> int:
    config = load_config()
    now = datetime.now(ZoneInfo(config.timezone))
    is_weekly_report = should_send_weekly_report(now)
    previous_state = load_state(config.state_path)

    evaluations: list[Evaluation] = []
    errors: list[str] = []
    for symbol_config in config.symbols:
        try:
            data = fetch_daily_data(symbol_config.symbol)
            evaluation = evaluate_symbol(
                symbol_config,
                data,
                now,
                config.investment,
                config.investment_currency,
                config.fx_rate,
            )
            chart_path = generate_chart(evaluation, config.chart_dir)
            evaluations.append(replace(evaluation, chart_path=chart_path))
            LOGGER.info("%s: %s %s点", evaluation.symbol, evaluation.status, evaluation.score.total)
        except Exception as exc:
            error = f"{symbol_config.symbol}: {type(exc).__name__}: {exc}"
            LOGGER.exception("Failed to evaluate %s", symbol_config.symbol)
            errors.append(error)

    decision = decide_notification(previous_state, evaluations, errors)
    should_notify = should_send_notification(config.notification_mode, is_weekly_report, decision.should_notify)
    run_result = EvaluationRun(
        evaluations=evaluations,
        errors=errors,
        is_weekly_report=is_weekly_report,
        should_notify=should_notify,
        notification_events=decision.events,
    )

    if should_notify:
        notifier = SlackNotifier.from_env()
        message = format_weekly_message(run_result) if is_weekly_report else format_daily_message(run_result)
        notifier.send_text(message)
        notifier.send_chart_files([evaluation.chart_path for evaluation in evaluations if evaluation.chart_path])
    else:
        LOGGER.info("No notification conditions were met. Slack notification skipped.")

    save_state(config.state_path, evaluations)
    return 1 if errors else 0


def should_send_weekly_report(now: datetime) -> bool:
    report_mode = os.getenv("REPORT_MODE", "").lower()
    if report_mode == "weekly":
        return True
    if report_mode == "daily":
        return False
    return now.weekday() == 5


def should_send_notification(notification_mode: str, is_weekly_report: bool, has_state_change: bool) -> bool:
    if is_weekly_report:
        return True
    if notification_mode == "always":
        return True
    return has_state_change
