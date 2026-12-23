"""Finds the best time to run an appliance. Pure logic, no network calls,
so it's easy to test."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

SLOT = timedelta(minutes=30)
UK = ZoneInfo("Europe/London")

OBJECTIVES = ("price", "carbon", "balanced")


@dataclass(frozen=True)
class Slot:
    start: datetime          # UTC
    price: float | None      # pence per kWh, inc. VAT
    carbon: int | None       # gCO2 per kWh


@dataclass(frozen=True)
class Window:
    slots: tuple[Slot, ...]

    @property
    def start(self) -> datetime:
        return self.slots[0].start

    @property
    def end(self) -> datetime:
        return self.slots[-1].start + SLOT

    @property
    def avg_price(self) -> float | None:
        prices = [s.price for s in self.slots]
        return None if None in prices else sum(prices) / len(prices)

    @property
    def avg_carbon(self) -> float | None:
        values = [s.carbon for s in self.slots]
        return None if None in values else sum(values) / len(values)

    def cost_pence(self, kwh: float) -> float | None:
        """Cost of using `kwh` spread evenly across the window."""
        return None if self.avg_price is None else self.avg_price * kwh

    def co2_grams(self, kwh: float) -> float | None:
        return None if self.avg_carbon is None else self.avg_carbon * kwh


def merge(prices: dict[datetime, float], carbon: dict[datetime, int]) -> list[Slot]:
    """Combine both sources into one time-ordered list of half-hour slots."""
    starts = sorted(set(prices) | set(carbon))
    return [Slot(t, prices.get(t), carbon.get(t)) for t in starts]


def candidate_windows(slots: list[Slot], hours: float, objective: str,
                      earliest: datetime | None = None,
                      finish_by: datetime | None = None) -> list[Window]:
    """Every run of back-to-back slots long enough for the appliance, where
    the data needed for `objective` exists in every slot."""
    n = max(1, round(hours * 2))
    need_price = objective in ("price", "balanced")
    need_carbon = objective in ("carbon", "balanced")
    windows = []
    for i in range(len(slots) - n + 1):
        run = tuple(slots[i:i + n])
        if any(b.start - a.start != SLOT for a, b in zip(run, run[1:])):
            continue  # gap in the data
        if need_price and any(s.price is None for s in run):
            continue
        if need_carbon and any(s.carbon is None for s in run):
            continue
        w = Window(run)
        if earliest and w.start < earliest:
            continue
        if finish_by and w.end > finish_by:
            continue
        windows.append(w)
    return windows


def rank(windows: list[Window], objective: str) -> list[Window]:
    """Best first. 'balanced' gives price and carbon equal weight after
    scaling each to 0-1 across the candidates."""
    if objective not in OBJECTIVES:
        raise ValueError(f"objective must be one of {OBJECTIVES}")
    if objective == "price":
        return sorted(windows, key=lambda w: w.avg_price)
    if objective == "carbon":
        return sorted(windows, key=lambda w: w.avg_carbon)

    def scaled(values):
        lo, hi = min(values), max(values)
        return [0.0 if hi == lo else (v - lo) / (hi - lo) for v in values]

    if not windows:
        return []
    p = scaled([w.avg_price for w in windows])
    c = scaled([w.avg_carbon for w in windows])
    scores = {id(w): 0.5 * pi + 0.5 * ci for w, pi, ci in zip(windows, p, c)}
    return sorted(windows, key=lambda w: scores[id(w)])


def pick_distinct(ranked: list[Window], k: int = 3) -> list[Window]:
    """Top k windows that don't overlap, so alternatives are genuinely different."""
    chosen: list[Window] = []
    for w in ranked:
        if all(w.end <= c.start or w.start >= c.end for c in chosen):
            chosen.append(w)
        if len(chosen) == k:
            break
    return chosen


@dataclass(frozen=True)
class Plan:
    best: Window
    alternatives: list[Window]
    now: Window | None       # starting straight away, for comparison
    worst: Window | None     # the most expensive (or dirtiest) time
    kwh: float


def make_plan(slots: list[Slot], hours: float, kwh: float, objective: str = "price",
              now: datetime | None = None, finish_by: datetime | None = None) -> Plan | None:
    earliest = None
    if now:
        # the slot that's already in progress counts as "now"
        earliest = now - (now - now.replace(minute=0, second=0, microsecond=0)) % SLOT
    windows = candidate_windows(slots, hours, objective, earliest, finish_by)
    ranked = rank(windows, objective)
    if not ranked:
        return None
    top = pick_distinct(ranked, 3)
    start_now = next((w for w in windows if w.start == earliest), None) if earliest else None
    return Plan(best=top[0], alternatives=top[1:], now=start_now, worst=ranked[-1], kwh=kwh)


def uk_time(dt: datetime, with_day: bool = False) -> str:
    local = dt.astimezone(UK)
    return local.strftime("%a %H:%M" if with_day else "%H:%M")


def day_label(dt: datetime, now: datetime) -> str:
    """'Today', 'Tomorrow' or the weekday, judged by the UK calendar date."""
    days = (dt.astimezone(UK).date() - now.astimezone(UK).date()).days
    if days == 0:
        return "Today"
    if days == 1:
        return "Tomorrow"
    return dt.astimezone(UK).strftime("%A")


def countdown(start: datetime, now: datetime) -> str:
    """How long until `start`, e.g. 'in 3h 20m'. 'now' if it has begun."""
    minutes = round((start - now).total_seconds() / 60)
    if minutes <= 0:
        return "now"
    hours, mins = divmod(minutes, 60)
    if hours == 0:
        return f"in {mins}m"
    return f"in {hours}h" if mins == 0 else f"in {hours}h {mins}m"


def price_level(value: float, upcoming: list[float]) -> str:
    """Is `value` cheap, average or pricey compared with the upcoming values?
    Splits the upcoming values into thirds. Works for carbon too."""
    if len(upcoming) < 3 or min(upcoming) == max(upcoming):
        return "average"
    below = sum(v < value for v in upcoming) / len(upcoming)
    if below < 1 / 3:
        return "cheap"
    if below >= 2 / 3:
        return "pricey"
    return "average"


def percent_less(better: float, worse: float) -> float | None:
    if worse <= 0:
        return None  # percentages mean nothing when the price is zero or negative
    return (worse - better) / worse * 100


def describe_cost(pence: float) -> str:
    if pence < 0:
        return f"you get paid about {abs(pence):.0f}p"
    if pence >= 100:
        return f"about £{pence / 100:.2f}"
    return f"about {pence:.0f}p"


def summary(plan: Plan, appliance_name: str, region: str) -> str:
    """Plain-English message, suitable for a terminal or a chat message."""
    b = plan.best
    lines = [
        f"Best time for {appliance_name[:1].lower() + appliance_name[1:]} in {region}:",
        f"  Start {uk_time(b.start, True)}, finish {uk_time(b.end)}",
    ]
    details = []
    if b.avg_price is not None:
        details.append(f"{b.avg_price:.1f}p/kWh, {describe_cost(b.cost_pence(plan.kwh))} per run")
    else:
        details.append("price not published yet (after ~4pm for tomorrow)")
    if b.avg_carbon is not None:
        details.append(f"{b.avg_carbon:.0f} gCO2/kWh")
    lines.append("  " + " · ".join(details))

    compare = plan.now if plan.now and plan.now.start != b.start else plan.worst
    if compare and compare.start != b.start:
        label = ("starting now" if compare is plan.now
                 else f"the worst time ({uk_time(compare.start, True)})")
        if b.avg_price is not None and compare.avg_price is not None:
            saved = compare.cost_pence(plan.kwh) - b.cost_pence(plan.kwh)
            pct = percent_less(b.avg_price, compare.avg_price)
            pct_txt = f", {pct:.0f}% cheaper" if pct is not None and pct > 0 else ""
            if saved >= 0.5:  # don't claim "Saves 0p"
                lines.append(f"  Saves {saved:.0f}p compared with {label}{pct_txt}")
        if b.avg_carbon is not None and compare.avg_carbon is not None:
            pct = percent_less(b.avg_carbon, compare.avg_carbon)
            if pct is not None and pct > 0:
                lines.append(f"  {pct:.0f}% lower carbon than {label}")
    if plan.alternatives:
        alts = ", ".join(f"{uk_time(w.start, True)}" for w in plan.alternatives)
        lines.append(f"  Other good start times: {alts}")
    return "\n".join(lines)
