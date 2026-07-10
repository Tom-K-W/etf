from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from app import should_send_notification, should_send_weekly_report


def test_always_notification_mode_sends_without_state_change() -> None:
    assert should_send_notification("always", is_weekly_report=False, has_state_change=False) is True


def test_changes_only_notification_mode_skips_without_state_change() -> None:
    assert should_send_notification("changes_only", is_weekly_report=False, has_state_change=False) is False


def test_weekly_report_always_sends() -> None:
    assert should_send_notification("changes_only", is_weekly_report=True, has_state_change=False) is True


def test_saturday_is_weekly_report_day() -> None:
    saturday = datetime(2026, 7, 4, tzinfo=ZoneInfo("Asia/Tokyo"))

    assert should_send_weekly_report(saturday) is True
