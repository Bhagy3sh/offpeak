"""Clients for the two open data sources. Neither needs an API key.

- Octopus Energy: half-hourly Agile electricity prices for each UK region.
- National Grid ESO Carbon Intensity API: half-hourly carbon forecast by postcode.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

import requests

try:
    # Use the operating system's certificates, like a browser does. Without
    # this, HTTPS can fail on school or office networks that inspect traffic.
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass

OCTOPUS = "https://api.octopus.energy/v1"
CARBON = "https://api.carbonintensity.org.uk"
TIMEOUT = 15
HEADERS = {"User-Agent": "offpeak-planner/0.1 (student project)"}

# Fallback if product discovery fails. Octopus occasionally launches a new
# Agile version, so we look up the current one first.
DEFAULT_AGILE_PRODUCT = "AGILE-24-10-01"

POSTCODE_RE = re.compile(r"^[A-Z]{1,2}[0-9][A-Z0-9]?\s*[0-9][A-Z]{2}$")


class DataSourceError(RuntimeError):
    """Raised when an API is unreachable or returns something unexpected."""


def normalise_postcode(postcode: str) -> str:
    """'sw1a 1aa' -> 'SW1A 1AA'. Raises ValueError if it isn't a UK postcode."""
    pc = re.sub(r"\s+", "", postcode.upper())
    if not POSTCODE_RE.match(pc):
        raise ValueError(f"'{postcode}' doesn't look like a full UK postcode, e.g. SW1A 1AA")
    return f"{pc[:-3]} {pc[-3:]}"


def outward_code(postcode: str) -> str:
    """The first half of a postcode ('SW1A 1AA' -> 'SW1A'), used by the carbon API."""
    return normalise_postcode(postcode).split(" ")[0]


def _get(url: str, **params) -> dict:
    try:
        resp = requests.get(url, params=params or None, headers=HEADERS, timeout=TIMEOUT)
        resp.raise_for_status()
        return resp.json()
    except (requests.RequestException, ValueError) as exc:
        raise DataSourceError(f"Couldn't fetch {url}: {exc}") from exc


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def _parse(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(timezone.utc)


def region_letter(postcode: str) -> str:
    """Electricity region letter (A-P) for a postcode, e.g. London is 'C'."""
    data = _get(f"{OCTOPUS}/industry/grid-supply-points/", postcode=normalise_postcode(postcode))
    results = data.get("results") or []
    if not results:
        raise DataSourceError(f"No electricity region found for {postcode}. Is it a real postcode?")
    return results[0]["group_id"].lstrip("_")


def current_agile_product() -> str:
    """Code of the Agile import tariff currently on sale."""
    try:
        data = _get(f"{OCTOPUS}/products/", brand="OCTOPUS_ENERGY", is_variable="true")
    except DataSourceError:
        return DEFAULT_AGILE_PRODUCT
    agile = [
        p for p in data.get("results", [])
        if p["code"].startswith("AGILE") and p.get("direction") == "IMPORT"
    ]
    if not agile:
        return DEFAULT_AGILE_PRODUCT
    return max(agile, key=lambda p: p["available_from"])["code"]


def agile_prices(region: str, start: datetime, end: datetime,
                 product: str | None = None) -> dict[datetime, float]:
    """Half-hourly prices in pence/kWh (inc. VAT), keyed by slot start (UTC).

    Octopus publishes the next day's prices at around 4pm UK time, so `end`
    beyond that simply returns fewer slots.
    """
    product = product or current_agile_product()
    tariff = f"E-1R-{product}-{region}"
    data = _get(
        f"{OCTOPUS}/products/{product}/electricity-tariffs/{tariff}/standard-unit-rates/",
        period_from=_iso(start), period_to=_iso(end), page_size=1500,
    )
    return {_parse(r["valid_from"]): float(r["value_inc_vat"]) for r in data.get("results", [])}


def carbon_forecast(postcode: str, start: datetime) -> tuple[str, dict[datetime, int]]:
    """Regional carbon intensity forecast (gCO2/kWh) for the next 48 hours.

    Returns (region name, {slot start: intensity}).
    """
    data = _get(f"{CARBON}/regional/intensity/{_iso(start)}/fw48h/postcode/{outward_code(postcode)}")
    body = data.get("data") or {}
    if isinstance(body, list):  # the API sometimes wraps this in a list
        body = body[0] if body else {}
    slots = {}
    for row in body.get("data", []):
        forecast = (row.get("intensity") or {}).get("forecast")
        if forecast is not None:
            slots[_parse(row["from"])] = int(forecast)
    return body.get("shortname", "your region"), slots


def fetch_all(postcode: str, now: datetime | None = None):
    """Everything the planner needs for one postcode.

    Returns (region name, prices, carbon), each keyed by UTC slot start.
    """
    now = now or datetime.now(timezone.utc)
    slot_start = now.replace(minute=0 if now.minute < 30 else 30, second=0, microsecond=0)
    region = region_letter(postcode)
    prices = agile_prices(region, slot_start, slot_start + timedelta(hours=48))
    name, carbon = carbon_forecast(postcode, slot_start)
    return name, prices, carbon
