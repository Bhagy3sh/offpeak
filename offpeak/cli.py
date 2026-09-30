"""Command line: python -m offpeak --postcode "SW1A 1AA" --appliance washing-machine"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta, timezone

from .appliances import APPLIANCES, Appliance
from .planner import OBJECTIVES, UK, make_plan, merge, summary
from .sources import DataSourceError, fetch_all, normalise_postcode


def positive(value: str) -> float:
    number = float(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("must be more than 0")
    return number


def hh_mm(value: str) -> str:
    try:
        hour, minute = (int(x) for x in value.split(":"))
        if 0 <= hour < 24 and 0 <= minute < 60:
            return value
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("use 24-hour HH:MM, e.g. 07:00")


def parse_finish_by(value: str, now: datetime) -> datetime:
    """'07:00' -> the next 07:00 UK time after now."""
    hour, minute = (int(x) for x in value.split(":"))
    local_now = now.astimezone(UK)
    target = local_now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if target <= local_now:
        target += timedelta(days=1)
    return target.astimezone(timezone.utc)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="offpeak",
        description="Find the cheapest or greenest time to run an appliance in the UK.",
    )
    parser.add_argument("--postcode", required=True, help='Full UK postcode, e.g. "SW1A 1AA"')
    parser.add_argument("--appliance", choices=APPLIANCES, default="washing-machine")
    parser.add_argument("--kwh", type=positive, help="Override energy used per run")
    parser.add_argument("--hours", type=positive, help="Override run time, in hours")
    parser.add_argument("--objective", choices=OBJECTIVES, default="price")
    parser.add_argument("--finish-by", type=hh_mm, help="Latest finish time, UK time, e.g. 07:00")
    parser.add_argument("--telegram", action="store_true", help="Also send the result on Telegram")
    args = parser.parse_args(argv)

    preset = APPLIANCES[args.appliance]
    kwh, hours = args.kwh or preset.kwh, args.hours or preset.hours
    name = preset.name if (args.kwh, args.hours) == (None, None) \
        else f"{preset.name} ({kwh:g} kWh, {hours:g} h)"
    appliance = Appliance(name, kwh, hours)

    try:
        postcode = normalise_postcode(args.postcode)
        now = datetime.now(timezone.utc)
        region, prices, carbon = fetch_all(postcode, now)
    except (ValueError, DataSourceError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    finish_by = parse_finish_by(args.finish_by, now) if args.finish_by else None
    plan = make_plan(merge(prices, carbon), appliance.hours, appliance.kwh,
                     args.objective, now=now, finish_by=finish_by)
    if plan is None:
        print("No suitable time found. Try a later --finish-by or a shorter run time.",
              file=sys.stderr)
        return 1

    text = summary(plan, appliance.name, region)
    print(text)
    if args.telegram:
        from .notify import send_telegram
        try:
            send_telegram(text)
        except (RuntimeError, OSError) as exc:
            print(f"\nNot sent to Telegram: {exc}", file=sys.stderr)
            return 1
        print("\nSent to Telegram.")
    return 0
