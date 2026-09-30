"""Web app: streamlit run app.py"""

from datetime import datetime, timedelta, timezone

import altair as alt
import streamlit as st

from offpeak.appliances import APPLIANCES
from offpeak.planner import UK, describe_cost, make_plan, merge, percent_less, uk_time
from offpeak.sources import DataSourceError, fetch_all, normalise_postcode

st.set_page_config(page_title="Offpeak", page_icon="⚡", layout="centered")


@st.cache_data(ttl=900, show_spinner="Fetching live prices and carbon forecast…")
def load(postcode: str):
    return fetch_all(postcode)


st.title("⚡ Offpeak")
st.caption("The cheapest and greenest time to use electricity where you live. "
           "Live Agile Octopus prices and National Grid carbon forecasts.")

with st.sidebar:
    postcode_in = st.text_input("Your postcode", "SW1A 1AA", key="postcode")
    appliance_key = st.selectbox("Appliance", list(APPLIANCES),
                                 format_func=lambda k: APPLIANCES[k].name, key="appliance")
    preset = APPLIANCES[appliance_key]
    kwh = st.number_input("Energy per run (kWh)", 0.1, 100.0, preset.kwh, 0.1, key=f"kwh-{appliance_key}",
                          help="Typical estimate. Check your appliance's manual or energy label.")
    hours = st.number_input("Run time (hours)", 0.5, 12.0, preset.hours, 0.5, key=f"hours-{appliance_key}")
    objective = st.radio("Optimise for", ["price", "carbon", "balanced"], key="objective",
                         format_func={"price": "Lowest cost", "carbon": "Lowest carbon",
                                      "balanced": "Balance both"}.get)

try:
    postcode = normalise_postcode(postcode_in)
    region, prices, carbon = load(postcode)
except ValueError as exc:
    st.error(str(exc))
    st.stop()
except DataSourceError as exc:
    st.error(f"Live data is unavailable right now. Try again in a minute. ({exc})")
    st.stop()

now = datetime.now(timezone.utc)
slots = merge(prices, carbon)
plan = make_plan(slots, hours, kwh, objective, now=now)

if plan is None:
    st.warning("Not enough upcoming data for a run that long. Tomorrow's prices are "
               "published around 4pm, so try a shorter run time or check back later.")
    st.stop()

best = plan.best
st.subheader(f"Start at {uk_time(best.start, True)}")
st.write(f"Finishes {uk_time(best.end, True)} · {region}")

compare = plan.now if plan.now and plan.now.start != best.start else plan.worst
compare_label = "vs starting now" if compare is plan.now else "vs the worst time"
cols = st.columns(3)
if best.avg_price is not None:
    cost = best.cost_pence(kwh)
    delta = None
    if compare.avg_price is not None and compare.start != best.start:
        delta = f"{compare.cost_pence(kwh) - cost:.0f}p saved {compare_label}"
    cols[0].metric("Cost per run", describe_cost(cost), delta)
    cols[1].metric("Average price", f"{best.avg_price:.1f}p/kWh")
else:
    cols[0].metric("Cost per run", "Not published yet")
    cols[1].caption("Octopus publishes tomorrow's prices around 4pm.")
if best.avg_carbon is not None:
    pct = percent_less(best.avg_carbon, compare.avg_carbon) if compare.avg_carbon else None
    cols[2].metric("Carbon", f"{best.avg_carbon:.0f} g/kWh",
                   f"{pct:.0f}% lower {compare_label}" if pct and pct > 0 else None)

if plan.alternatives:
    st.write("Other good start times: " + ", ".join(uk_time(w.start, True) for w in plan.alternatives))

# Chart: price and carbon over time with the recommended window shaded.
# Data is passed as plain lists (not a DataFrame) so Altair doesn't need pyarrow,
# which can fail to load on Windows when the project path is very long.
def uk_iso(dt: datetime) -> str:
    return dt.astimezone(UK).strftime("%Y-%m-%dT%H:%M:%S")


upcoming = [s for s in slots if s.start + timedelta(minutes=30) > now]
shade = alt.Chart(alt.Data(values=[{"start": uk_iso(best.start), "end": uk_iso(best.end)}])) \
    .mark_rect(opacity=0.18, color="#0B6E68").encode(x="start:T", x2="end:T")


def line(field: str, title: str, color: str):
    rows = [{"time": uk_iso(s.start), "value": getattr(s, field)}
            for s in upcoming if getattr(s, field) is not None]
    return alt.Chart(alt.Data(values=rows)).mark_line(interpolate="step-after", color=color).encode(
        x=alt.X("time:T", title=None, axis=alt.Axis(format="%a %H:%M")),
        y=alt.Y("value:Q", title=title),
        tooltip=[alt.Tooltip("time:T", title="Time", format="%a %H:%M"),
                 alt.Tooltip("value:Q", title=title, format=".1f")],
    )


st.markdown("#### Price")
st.altair_chart(shade + line("price", "p/kWh", "#1f5fa8"), use_container_width=True)
st.markdown("#### Carbon intensity")
st.altair_chart(shade + line("carbon", "gCO2/kWh", "#2e7d4f"), use_container_width=True)

st.caption(
    "Prices are Agile Octopus unit rates including VAT for your region; they only help you save "
    "money if you're on a half-hourly tariff. Tomorrow's prices appear around 4pm. Carbon figures "
    "are National Grid ESO regional forecasts. Appliance energy figures are estimates."
)
