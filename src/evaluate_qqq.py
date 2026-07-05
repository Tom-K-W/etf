from __future__ import annotations

import json
import logging
import os
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import requests
import yfinance as yf


LOGGER = logging.getLogger(__name__)
CONFIG_PATH = Path(os.getenv("CONFIG_PATH", "config.json"))
DEFAULT_SYMBOL = "QQQ"
DEFAULT_TIMEZONE = "Asia/Tokyo"
NOTICE = "これは自動売買ではなく、事前ルールに基づく評価です"


@dataclass(frozen=True)
class AppConfig:
    symbol: str
    entry_price: float | None
    position_size: float | None
    timezone: str


@dataclass(frozen=True)
class MarketMetrics:
    symbol: str
    evaluated_at: datetime
    close: float
    ma20: float
    ma100: float
    previous_5day_high: float


@dataclass(frozen=True)
class EvaluationResult:
    status: str
    reasons: list[str]
    profit_loss_pct: float | None


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s - %(message)s",
    )


def parse_optional_float(value: Any, name: str) -> float | None:
    if value is None or value == "":
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a number or null") from exc
    if parsed <= 0:
        raise ValueError(f"{name} must be greater than 0")
    return parsed


def load_config(path: Path = CONFIG_PATH) -> AppConfig:
    raw: dict[str, Any] = {}
    if path.exists():
        LOGGER.info("Loading config from %s", path)
        with path.open("r", encoding="utf-8") as file:
            raw = json.load(file)
    else:
        LOGGER.info("Config file %s was not found. Using defaults and environment variables.", path)

    symbol = str(os.getenv("SYMBOL", raw.get("symbol", DEFAULT_SYMBOL))).strip().upper()
    timezone = str(os.getenv("TIMEZONE", raw.get("timezone", DEFAULT_TIMEZONE))).strip()
    entry_price = parse_optional_float(os.getenv("ENTRY_PRICE", raw.get("entry_price")), "entry_price")
    position_size = parse_optional_float(os.getenv("POSITION_SIZE", raw.get("position_size")), "position_size")

    if not symbol:
        raise ValueError("symbol must not be empty")
    try:
        ZoneInfo(timezone)
    except Exception as exc:
        raise ValueError(f"timezone is invalid: {timezone}") from exc

    return AppConfig(
        symbol=symbol,
        entry_price=entry_price,
        position_size=position_size,
        timezone=timezone,
    )


def fetch_daily_data(symbol: str):
    LOGGER.info("Fetching daily data for %s with yfinance", symbol)
    data = yf.download(
        tickers=symbol,
        period="160d",
        interval="1d",
        auto_adjust=True,
        progress=False,
        threads=False,
    )
    if data.empty:
        raise RuntimeError(f"No market data was returned for {symbol}")

    if hasattr(data.columns, "nlevels") and data.columns.nlevels > 1:
        data.columns = data.columns.get_level_values(0)

    required_columns = {"Close", "High"}
    missing_columns = required_columns - set(data.columns)
    if missing_columns:
        raise RuntimeError(f"Market data is missing required columns: {sorted(missing_columns)}")

    data = data.dropna(subset=["Close", "High"]).copy()
    if len(data) < 101:
        raise RuntimeError(f"Not enough daily data to calculate indicators. Required 101 rows, got {len(data)}")
    return data


def calculate_metrics(symbol: str, timezone: str) -> MarketMetrics:
    data = fetch_daily_data(symbol)

    close_series = data["Close"]
    high_series = data["High"]
    latest_close = float(close_series.iloc[-1])
    ma20 = float(close_series.rolling(window=20).mean().iloc[-1])
    ma100 = float(close_series.rolling(window=100).mean().iloc[-1])
    previous_5day_high = float(high_series.iloc[-6:-1].max())

    if any(value != value for value in [latest_close, ma20, ma100, previous_5day_high]):
        raise RuntimeError("Calculated metrics contain NaN values")

    return MarketMetrics(
        symbol=symbol,
        evaluated_at=datetime.now(ZoneInfo(timezone)),
        close=latest_close,
        ma20=ma20,
        ma100=ma100,
        previous_5day_high=previous_5day_high,
    )


def evaluate(metrics: MarketMetrics, entry_price: float | None) -> EvaluationResult:
    is_holding = entry_price is not None
    buy_candidate = (
        metrics.close > metrics.ma20
        and metrics.close > metrics.ma100
        and metrics.close > metrics.previous_5day_high
    )

    if not is_holding:
        if buy_candidate:
            return EvaluationResult(
                status="買い候補",
                reasons=[
                    "終値が20日移動平均線を上回っています",
                    "終値が100日移動平均線を上回っています",
                    "終値が当日を含まない過去5営業日の高値を上回っています",
                ],
                profit_loss_pct=None,
            )
        return EvaluationResult(
            status="見送り",
            reasons=build_buy_rejection_reasons(metrics),
            profit_loss_pct=None,
        )

    profit_loss_pct = (metrics.close / entry_price - 1) * 100
    if profit_loss_pct >= 12:
        return EvaluationResult(
            status="利確候補",
            reasons=[f"買値からの損益率が+12%以上です（{profit_loss_pct:.2f}%）"],
            profit_loss_pct=profit_loss_pct,
        )
    if profit_loss_pct <= -4:
        return EvaluationResult(
            status="損切り警戒",
            reasons=[f"買値からの損益率が-4%以下です（{profit_loss_pct:.2f}%）"],
            profit_loss_pct=profit_loss_pct,
        )
    if metrics.close > metrics.ma20:
        return EvaluationResult(
            status="保有継続",
            reasons=[
                "保有中です",
                "終値が20日移動平均線を上回っています",
                "買値からの損益率が+12%未満かつ-4%より上です",
            ],
            profit_loss_pct=profit_loss_pct,
        )
    return EvaluationResult(
        status="見送り",
        reasons=[
            "保有中ですが、終値が20日移動平均線を上回っていません",
            "利確候補または損切り警戒の条件には該当していません",
        ],
        profit_loss_pct=profit_loss_pct,
    )


def build_buy_rejection_reasons(metrics: MarketMetrics) -> list[str]:
    reasons: list[str] = []
    if metrics.close <= metrics.ma20:
        reasons.append("終値が20日移動平均線を上回っていません")
    if metrics.close <= metrics.ma100:
        reasons.append("終値が100日移動平均線を上回っていません")
    if metrics.close <= metrics.previous_5day_high:
        reasons.append("終値が当日を含まない過去5営業日の高値を上回っていません")
    return reasons or ["買い候補条件を満たしていません"]


def format_currency(value: float) -> str:
    return f"${value:,.2f}"


def format_message(
    config: AppConfig,
    metrics: MarketMetrics,
    result: EvaluationResult,
    is_error: bool = False,
) -> str:
    title = "QQQ スイングトレード評価エラー" if is_error else "QQQ スイングトレード評価"
    lines = [
        f"*{title}*",
        f"- 銘柄: {metrics.symbol}",
        f"- 評価日時: {metrics.evaluated_at.strftime('%Y-%m-%d %H:%M:%S %Z')}",
        f"- 最新終値: {format_currency(metrics.close)}",
        f"- 20日移動平均: {format_currency(metrics.ma20)}",
        f"- 100日移動平均: {format_currency(metrics.ma100)}",
        f"- 過去5営業日高値: {format_currency(metrics.previous_5day_high)}",
    ]
    if config.entry_price is not None:
        lines.append(f"- 買値: {format_currency(config.entry_price)}")
    if result.profit_loss_pct is not None:
        lines.append(f"- 損益率: {result.profit_loss_pct:.2f}%")
    lines.extend(
        [
            f"- 判定結果: *{result.status}*",
            f"- 理由: {' / '.join(result.reasons)}",
            f"- 注意書き: {NOTICE}",
        ]
    )
    return "\n".join(lines)


def format_error_message(symbol: str, timezone: str, error: Exception) -> str:
    evaluated_at = datetime.now(ZoneInfo(timezone))
    return "\n".join(
        [
            "*QQQ スイングトレード評価エラー*",
            f"- 銘柄: {symbol}",
            f"- 評価日時: {evaluated_at.strftime('%Y-%m-%d %H:%M:%S %Z')}",
            f"- 判定結果: *エラー*",
            f"- 理由: {type(error).__name__}: {error}",
            f"- 注意書き: {NOTICE}",
        ]
    )


def send_slack_message(webhook_url: str, text: str) -> None:
    LOGGER.info("Sending Slack notification")
    try:
        response = requests.post(webhook_url, json={"text": text}, timeout=15)
        response.raise_for_status()
    except requests.RequestException as exc:
        status = getattr(exc.response, "status_code", None)
        body = getattr(exc.response, "text", "")
        raise RuntimeError(f"Slack notification failed. status={status}, body={body}") from exc


def notify_error(webhook_url: str | None, config: AppConfig | None, error: Exception) -> None:
    timezone = config.timezone if config else DEFAULT_TIMEZONE
    symbol = config.symbol if config else DEFAULT_SYMBOL
    error_message = format_error_message(symbol, timezone, error)
    LOGGER.error("Evaluation failed: %s", error_message)
    if not webhook_url:
        LOGGER.error("SLACK_WEBHOOK_URL is not set. Could not send error notification.")
        return
    send_slack_message(webhook_url, error_message)


def main() -> int:
    setup_logging()
    webhook_url = os.getenv("SLACK_WEBHOOK_URL")
    config: AppConfig | None = None

    try:
        config = load_config()
        metrics = calculate_metrics(config.symbol, config.timezone)
        result = evaluate(metrics, config.entry_price)
        message = format_message(config, metrics, result)
        LOGGER.info("Evaluation result: %s", result.status)
        LOGGER.info("Notification message:\n%s", message)

        if not webhook_url:
            raise RuntimeError("SLACK_WEBHOOK_URL is not set")
        send_slack_message(webhook_url, message)
        return 0
    except Exception as exc:
        try:
            notify_error(webhook_url, config, exc)
        except Exception as notify_exc:
            LOGGER.exception("Failed to send error notification: %s", notify_exc)
        LOGGER.exception("QQQ evaluation failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
