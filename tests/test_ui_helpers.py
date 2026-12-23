"""Tests for the small helpers the web app uses: labels, countdown, price level, reminder."""

from datetime import datetime, timedelta, timezone

import pytest

from offpeak.planner import countdown, day_label, price_level
from offpeak.reminder import make_ics

NOW = datetime(2026, 1, 15, 20, 0, tzinfo=timezone.utc)  # January, so UK time = UTC


def test_day_label_today_tomorrow_and_weekday():
    assert day_label(NOW + timedelta(hours=1), NOW) == "Today"
    assert day_label(NOW + timedelta(hours=5), NOW) == "Tomorrow"   # 01:00 on the 16th
    assert day_label(NOW + timedelta(days=3), NOW) == "Sunday"      # 18 Jan 2026


def test_day_label_uses_uk_date_not_utc_date():
    # 23:30 UTC on 30 June is 00:30 BST on 1 July, so it is "Tomorrow" for a UK user.
    now = datetime(2026, 6, 30, 12, 0, tzinfo=timezone.utc)
    assert day_label(datetime(2026, 6, 30, 23, 30, tzinfo=timezone.utc), now) == "Tomorrow"


@pytest.mark.parametrize("minutes, text", [
    (-5, "now"), (0, "now"), (25, "in 25m"), (60, "in 1h"), (200, "in 3h 20m"),
])
def test_countdown(minutes, text):
    assert countdown(NOW + timedelta(minutes=minutes), NOW) == text


def test_price_level_thirds():
    values = [5, 10, 15, 20, 25, 30]
    assert price_level(5, values) == "cheap"
    assert price_level(15, values) == "average"
    assert price_level(30, values) == "pricey"


def test_price_level_handles_negative_prices():
    assert price_level(-3, [-3, 10, 20, 30]) == "cheap"


def test_price_level_needs_variety():
    assert price_level(10, [10, 10, 10, 10]) == "average"
    assert price_level(10, [10, 20]) == "average"


def test_ics_has_event_alarm_and_crlf():
    start = datetime(2026, 1, 16, 2, 30, tzinfo=timezone.utc)
    ics = make_ics(start, start + timedelta(hours=2), "Start the washing machine",
                   "Cheapest time, 5p/kWh", NOW, lead_minutes=15)
    assert ics.startswith("BEGIN:VCALENDAR\r\n") and ics.endswith("END:VCALENDAR\r\n")
    assert "DTSTART:20260116T023000Z" in ics
    assert "DTEND:20260116T043000Z" in ics
    assert "TRIGGER:-PT15M" in ics
    assert "\n" not in ics.replace("\r\n", "")  # no bare line feeds


def test_ics_escapes_special_characters():
    start = datetime(2026, 1, 16, 2, 30, tzinfo=timezone.utc)
    ics = make_ics(start, start + timedelta(hours=1), "a, b; c", "line1\nline2", NOW)
    assert "SUMMARY:a\\, b\\; c" in ics
    assert "DESCRIPTION:line1\\nline2" in ics


def test_ics_converts_uk_time_to_utc():
    from zoneinfo import ZoneInfo
    start = datetime(2026, 7, 1, 2, 30, tzinfo=ZoneInfo("Europe/London"))  # BST
    ics = make_ics(start, start + timedelta(hours=1), "x", "y", NOW)
    assert "DTSTART:20260701T013000Z" in ics


def test_ics_rejects_naive_datetimes():
    with pytest.raises(ValueError):
        make_ics(datetime(2026, 1, 16, 2, 30), datetime(2026, 1, 16, 4, 30), "x", "y", NOW)
