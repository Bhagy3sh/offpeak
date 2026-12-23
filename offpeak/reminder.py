"""Builds a calendar reminder (.ics file) for the best start time. Pure logic,
no network. Any calendar app (Google, Apple, Outlook) can open it."""

from datetime import datetime, timedelta, timezone


def _escape(text: str) -> str:
    """iCalendar text needs backslashes, commas, semicolons and newlines escaped."""
    return (text.replace("\\", "\\\\").replace(";", "\\;")
                .replace(",", "\\,").replace("\n", "\\n"))


def _utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def make_ics(start: datetime, end: datetime, title: str, description: str,
             now: datetime, lead_minutes: int = 10) -> str:
    """One event from `start` to `end`, with an alarm `lead_minutes` before it."""
    if start.tzinfo is None or end.tzinfo is None or now.tzinfo is None:
        raise ValueError("datetimes must be timezone-aware")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Offpeak//EN",
        "BEGIN:VEVENT",
        f"UID:{_utc(start)}@offpeak",
        f"DTSTAMP:{_utc(now)}",
        f"DTSTART:{_utc(start)}",
        f"DTEND:{_utc(end)}",
        f"SUMMARY:{_escape(title)}",
        f"DESCRIPTION:{_escape(description)}",
        "BEGIN:VALARM",
        "ACTION:DISPLAY",
        f"DESCRIPTION:{_escape(title)}",
        f"TRIGGER:-PT{lead_minutes}M",
        "END:VALARM",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    return "\r\n".join(lines) + "\r\n"  # the format requires CRLF line endings
