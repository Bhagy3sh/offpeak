"""Web app: streamlit run app.py

Designed with BJ Fogg's model (Behaviour = Motivation + Ability + Prompt):
  Ability     two taps to an answer, postcode remembered in the URL, plain "set delay start" advice
  Motivation  "right now" price signal, yearly £ and carbon impact (clearly labelled as estimates)
  Prompt      calendar reminder just before the start time
  Celebration an "I've set it" button with instant positive feedback (Tiny Habits)
"""

from datetime import datetime, timedelta, timezone
from html import escape

import altair as alt
import streamlit as st

from offpeak.appliances import APPLIANCES
from offpeak.planner import (UK, countdown, day_label, describe_cost, make_plan, merge,
                             percent_less, price_level, uk_time)
from offpeak.reminder import make_ics
from offpeak.sources import DataSourceError, fetch_all, normalise_postcode

st.set_page_config(page_title="Offpeak: when to use electricity", page_icon="⚡", layout="centered")

VOLT, AMBER, MINT, CORAL = "#C8FF3D", "#FFB547", "#3DDC97", "#FF6B6B"
MUTED = "#8A97AD"

APPLIANCE_LABELS = {"washing-machine": "🧺 Washing machine", "dishwasher": "🍽️ Dishwasher",
                    "tumble-dryer": "👕 Tumble dryer", "ev": "🚗 Electric car"}
OBJECTIVE_LABELS = {"price": "💷 Cheapest", "carbon": "🌱 Greenest", "balanced": "⚖️ Balanced"}

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;700&family=JetBrains+Mono:wght@500;700&display=swap');
:root { --volt:#C8FF3D; --amber:#FFB547; --mint:#3DDC97; --coral:#FF6B6B; --muted:#8A97AD;
        --card:rgba(255,255,255,.045); --line:rgba(255,255,255,.09); }
.stApp { background:
    radial-gradient(900px 500px at 85% -10%, rgba(200,255,61,.10), transparent 60%),
    radial-gradient(700px 500px at -10% 10%, rgba(53,224,255,.08), transparent 60%),
    linear-gradient(rgba(255,255,255,.025) 1px, transparent 1px) 0 0/48px 48px,
    linear-gradient(90deg, rgba(255,255,255,.025) 1px, transparent 1px) 0 0/48px 48px,
    #070B14; }
html, body, .stApp, .stMarkdown, button, input, textarea { font-family:'Space Grotesk', system-ui, sans-serif; }
[data-testid="stIconMaterial"] { font-family:'Material Symbols Rounded' !important; }
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"] { display:none; }
header[data-testid="stHeader"] { background:transparent; }
.block-container { max-width:760px; padding-top:1.6rem; padding-bottom:4rem; }
.mono { font-family:'JetBrains Mono', ui-monospace, monospace; }

.topbar { display:flex; justify-content:space-between; align-items:center; margin-bottom:.4rem; }
.logo { font-size:1.5rem; font-weight:700; letter-spacing:-.02em; }
.logo b { color:var(--volt); text-shadow:0 0 18px rgba(200,255,61,.55); }
.live { font-size:.78rem; color:var(--muted); display:flex; align-items:center; gap:.45rem; }
.live i { width:8px; height:8px; border-radius:50%; background:var(--volt);
          box-shadow:0 0 0 0 rgba(200,255,61,.7); animation:pulse 2s infinite; }
@keyframes pulse { 70% { box-shadow:0 0 0 9px rgba(200,255,61,0); } 100% { box-shadow:0 0 0 0 rgba(200,255,61,0); } }
.tagline { color:var(--muted); margin:0 0 1.2rem; }
.step { font-size:.74rem; letter-spacing:.14em; text-transform:uppercase; color:var(--muted); margin:1.1rem 0 .3rem; }

.hero { position:relative; overflow:hidden; border:1px solid rgba(200,255,61,.28); border-radius:22px;
        padding:1.5rem 1.6rem 1.3rem; margin-top:.8rem;
        background:linear-gradient(160deg, rgba(200,255,61,.10), rgba(16,24,39,.85) 55%);
        box-shadow:0 0 60px rgba(200,255,61,.08); }
.eyebrow { font-size:.74rem; letter-spacing:.16em; text-transform:uppercase; color:var(--volt); }
.big { font-family:'JetBrains Mono', monospace; font-weight:700; line-height:1; margin:.35rem 0 .2rem;
       font-size:clamp(4rem, 17vw, 7rem); color:var(--volt); text-shadow:0 0 38px rgba(200,255,61,.45); }
.when { font-size:1.05rem; }
.when b { color:#fff; }
.stats { display:grid; grid-template-columns:repeat(auto-fit, minmax(150px, 1fr)); gap:.7rem; margin-top:1.2rem; }
.cell { background:var(--card); border:1px solid var(--line); border-radius:14px; padding:.75rem .9rem; }
.cell .k { font-size:.7rem; letter-spacing:.1em; text-transform:uppercase; color:var(--muted); }
.cell .v { font-size:1.4rem; font-weight:700; margin:.1rem 0; }
.cell .s { font-size:.8rem; color:var(--muted); }
.cell.price .v { color:var(--amber); } .cell.carbon .v { color:var(--mint); } .cell.save .v { color:var(--volt); }

.now { display:flex; gap:.7rem; align-items:center; margin-top:.9rem; padding:.7rem 1rem; border-radius:14px;
       border:1px solid var(--line); background:var(--card); font-size:.95rem; }
.now .dot { width:10px; height:10px; border-radius:50%; flex:none; }
.now.cheap { border-color:rgba(200,255,61,.4); } .now.cheap .dot { background:var(--volt); box-shadow:0 0 12px var(--volt); }
.now.average .dot { background:var(--amber); }
.now.pricey { border-color:rgba(255,107,107,.4); } .now.pricey .dot { background:var(--coral); box-shadow:0 0 12px var(--coral); }

.card { border:1px solid var(--line); background:var(--card); border-radius:18px; padding:1rem 1.2rem; margin:.9rem 0 .7rem; }
.card h4 { margin:0 0 .35rem; font-size:1.05rem; }
.card p { margin:.2rem 0; color:#C5CFDF; }
.card .hint { color:var(--muted); font-size:.82rem; }
.impact { display:grid; grid-template-columns:repeat(auto-fit, minmax(160px, 1fr)); gap:.8rem; margin-top:.5rem; }
.impact .n { font-family:'JetBrains Mono', monospace; font-size:1.7rem; font-weight:700; }
.chips { display:flex; flex-wrap:wrap; gap:.5rem; margin-top:.4rem; }
.chip { border:1px solid var(--line); border-radius:999px; padding:.3rem .8rem; font-size:.9rem; background:var(--card); }
.tally { margin-top:.6rem; padding:.6rem 1rem; border-radius:12px; background:rgba(200,255,61,.08);
         border:1px solid rgba(200,255,61,.25); font-size:.92rem; }

/* Streamlit widgets: primary buttons are volt, so their text must be dark to stay readable */
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primary"] p { color:#0A0F1A !important; font-weight:700; }
[data-testid="stBaseButton-primary"] { box-shadow:0 0 22px rgba(200,255,61,.25); }
[data-testid="stExpander"] { border-color:var(--line); background:var(--card); border-radius:14px; }
</style>
"""


def html(markup: str) -> None:
    """Render raw HTML. Markdown treats indented lines and blank lines as code/paragraph
    breaks, so strip both before sending."""
    flat = "\n".join(line.strip() for line in markup.splitlines() if line.strip())
    st.markdown(flat, unsafe_allow_html=True)


@st.cache_data(ttl=900, show_spinner="Fetching live prices and carbon forecast…")
def load(postcode: str):
    region, prices, carbon = fetch_all(postcode)
    return region, prices, carbon, datetime.now(timezone.utc)


html(CSS)

# ---------- Step 1: what and where (Ability: two taps, remembered in the URL) ----------
params = st.query_params
saved_appliance = params.get("a") if params.get("a") in APPLIANCES else "washing-machine"

topbar = st.empty()  # filled in once we know when the data was fetched
html('<p class="tagline">The cheapest and greenest time to run your appliances, '
     'from live UK electricity prices and carbon forecasts.</p>')

html('<div class="step">1 · What are you running?</div>')
appliance_key = st.pills("Appliance", list(APPLIANCES), default=saved_appliance, key="appliance",
                         format_func=APPLIANCE_LABELS.get, label_visibility="collapsed") or saved_appliance
preset = APPLIANCES[appliance_key]

html('<div class="step">2 · Where, and what matters most?</div>')
col_pc, col_obj = st.columns([2, 3])
postcode_in = col_pc.text_input("Postcode", params.get("pc", "SW1A 1AA"), key="postcode",
                                label_visibility="collapsed", placeholder="Your postcode")
objective = col_obj.segmented_control("Optimise for", list(OBJECTIVE_LABELS), default="price",
                                      key="objective", format_func=OBJECTIVE_LABELS.get,
                                      label_visibility="collapsed") or "price"

with st.expander("Fine-tune (optional)"):
    kwh = st.number_input("Energy per run (kWh)", 0.1, 100.0, preset.kwh, 0.1, key=f"kwh-{appliance_key}",
                          help="Typical estimate. Check your appliance's manual or energy label.")
    hours = st.number_input("Run time (hours)", 0.5, 12.0, preset.hours, 0.5, key=f"hours-{appliance_key}")
    runs_per_week = st.number_input("Runs per week (for the yearly estimate)", 1, 21, preset.runs_per_week,
                                    key=f"runs-{appliance_key}")

try:
    postcode = normalise_postcode(postcode_in)
    region, prices, carbon, fetched = load(postcode)
except ValueError as exc:
    st.error(str(exc))
    st.stop()
except DataSourceError as exc:
    st.error(f"Live data is unavailable right now. Try again in a minute. ({exc})")
    st.stop()

# Bookmark this page and the app opens already set up for you.
params["pc"], params["a"] = postcode, appliance_key

topbar.markdown(f'<div class="topbar"><div class="logo">⚡ off<b>peak</b></div>'
                f'<div class="live"><i></i>LIVE · updated {uk_time(fetched)}</div></div>',
                unsafe_allow_html=True)

now = datetime.now(timezone.utc)
slots = merge(prices, carbon)
plan = make_plan(slots, hours, kwh, objective, now=now)

if plan is None:
    st.warning("Not enough upcoming data for a run that long. Tomorrow's prices are "
               "published around 4pm, so try a shorter run time or check back later.")
    st.stop()

best = plan.best
compare = plan.now if plan.now and plan.now.start != best.start else plan.worst
compare_label = "vs starting now" if compare is plan.now else "vs the worst time"
start_now = best.start <= now

# ---------- The answer ----------
cost = best.cost_pence(kwh)
saved_pence = None
if cost is not None and compare.avg_price is not None:
    diff = compare.cost_pence(kwh) - cost
    saved_pence = diff if diff >= 0.5 else None  # don't claim "saves 0p"
saved_grams = None
if best.avg_carbon is not None and compare.avg_carbon is not None:
    diff = (compare.avg_carbon - best.avg_carbon) * kwh
    saved_grams = diff if diff > 0 else None

cells = []
if cost is not None:
    cells.append(f'<div class="cell price"><div class="k">Cost per run</div>'
                 f'<div class="v">{escape(describe_cost(cost))}</div>'
                 f'<div class="s">{best.avg_price:.1f}p per kWh</div></div>')
else:
    cells.append('<div class="cell price"><div class="k">Cost per run</div><div class="v">Not published yet</div>'
                 '<div class="s">Prices for tomorrow appear around 4pm</div></div>')
if saved_pence is not None:
    cells.append(f'<div class="cell save"><div class="k">You save</div><div class="v">{saved_pence:.0f}p</div>'
                 f'<div class="s">{compare_label}</div></div>')
if best.avg_carbon is not None:
    pct = percent_less(best.avg_carbon, compare.avg_carbon) if compare.avg_carbon else None
    sub = f"{pct:.0f}% lower {compare_label}" if pct and pct > 0 else "grams of CO₂ per kWh"
    cells.append(f'<div class="cell carbon"><div class="k">Carbon</div><div class="v">{best.avg_carbon:.0f} g/kWh</div>'
                 f'<div class="s">{sub}</div></div>')

html(f"""
<div class="hero">
<div class="eyebrow">{"Start now" if start_now else "Best time to start"} · {escape(region)}</div>
<div class="big">{uk_time(best.start)}</div>
<div class="when">{day_label(best.start, now)} · finishes <b>{uk_time(best.end)}</b> · <b>{countdown(best.start, now)}</b></div>
<div class="stats">{"".join(cells)}</div>
</div>""")

# "Right now" signal: is it a good moment, compared with the rest of the forecast?
current = next((s for s in slots if s.start <= now < s.start + timedelta(minutes=30)), None)
field, unit = ("carbon", "g CO₂/kWh") if objective == "carbon" else ("price", "p/kWh")
upcoming = [s for s in slots if s.start + timedelta(minutes=30) > now]
upcoming_values = [getattr(s, field) for s in upcoming if getattr(s, field) is not None]
if current is not None and getattr(current, field) is not None:
    value = getattr(current, field)
    level = price_level(value, upcoming_values)
    advice = {"cheap": "A good time to run it.", "average": "Fine, but there are better times.",
              "pricey": "Hold off if you can."}[level]
    html(f'<div class="now {level}"><span class="dot"></span>'
         f'<span>Right now: <b>{value:.1f} {unit}</b> · {level}. {advice}</span></div>')

# ---------- Do it now (Prompt + Ability + Celebration) ----------
if start_now:
    tip = "This is the best slot, so just press start."
elif appliance_key == "ev":
    tip = f"In your car or charger app, schedule charging to start at <b>{uk_time(best.start)}</b>."
else:
    delay_h = max(1, round((best.start - now).total_seconds() / 3600))
    tip = (f"Load it, then set the <b>delay start to about {delay_h}h</b>. "
           "You don't need to be up at that time.")
html(f'<div class="card"><h4>Do it in 10 seconds</h4><p>{tip}</p></div>')

col_done, col_remind = st.columns(2)
done = col_done.button("✅ I've set it", type="primary", width="stretch")
ics = make_ics(best.start, best.end, f"Start the {preset.name.split(' (')[0].lower()}",
               f"Best time found by Offpeak. {plan.kwh:g} kWh, about {describe_cost(cost) if cost is not None else 'price not published yet'}.",
               now)
col_remind.download_button("🔔 Remind me", ics, "offpeak-reminder.ics", "text/calendar",
                           on_click="ignore", width="stretch",
                           help="Opens in your calendar app with an alert 10 minutes before.")

if done:
    # Celebrate straight away: positive feedback is what turns a tiny action into a habit.
    st.session_state["shifts"] = st.session_state.get("shifts", 0) + 1
    st.session_state["pence"] = st.session_state.get("pence", 0) + (saved_pence or 0)
    st.session_state["grams"] = st.session_state.get("grams", 0) + (saved_grams or 0)
    st.toast("Nice one! You just made your home a bit cheaper and greener.", icon="⚡")
    if st.session_state["shifts"] == 1:
        st.balloons()
if st.session_state.get("shifts"):
    bits = [f'{st.session_state["shifts"]} run{"s" if st.session_state["shifts"] != 1 else ""} shifted']
    if st.session_state["pence"]:
        bits.append(f'about {st.session_state["pence"]:.0f}p saved')
    if st.session_state["grams"]:
        bits.append(f'{st.session_state["grams"]:.0f} g CO₂ avoided')
    html(f'<div class="tally">⚡ This visit: {" · ".join(bits)}</div>')

# ---------- Motivation: what this adds up to ----------
if saved_pence or saved_grams:
    parts = []
    if saved_pence:
        parts.append(f'<div><div class="n" style="color:var(--volt)">£{saved_pence * runs_per_week * 52 / 100:.0f}</div>'
                     f'<div class="hint">a year on a half-hourly tariff</div></div>')
    if saved_grams:
        parts.append(f'<div><div class="n" style="color:var(--mint)">{saved_grams * runs_per_week * 52 / 1000:.0f} kg</div>'
                     f'<div class="hint">less CO₂ a year, on any tariff</div></div>')
    html(f"""
<div class="card"><h4>If you did this every time</h4>
<div class="impact">{"".join(parts)}</div>
<p class="hint">Estimate: today's saving {compare_label}, repeated {runs_per_week} times a week.
Real savings vary day to day. Change the numbers under "Fine-tune".</p></div>""")

# ---------- Timeline ----------
# Data is passed as plain lists (not a DataFrame) so Altair doesn't need pyarrow,
# which can fail to load on Windows when the project path is very long.
def uk_iso(dt: datetime) -> str:
    return dt.astimezone(UK).strftime("%Y-%m-%dT%H:%M:%S")


def bars(field: str, title: str, dim: str):
    rows = [{"start": uk_iso(s.start), "end": uk_iso(s.start + timedelta(minutes=30)),
             "value": getattr(s, field), "zero": 0,
             "tag": "Recommended" if best.start <= s.start < best.end else "Other"}
            for s in upcoming if getattr(s, field) is not None]
    chart = alt.Chart(alt.Data(values=rows)).mark_rect(stroke="#070B14", strokeWidth=1).encode(
        x=alt.X("start:T", title=None, axis=alt.Axis(format="%a %H:%M", tickCount=6, labelAngle=0)),
        x2="end:T",
        y=alt.Y("value:Q", title=title),
        y2="zero:Q",  # draw each column from zero up (or down, if the price is negative)
        color=alt.Color("tag:N", legend=None,
                        scale=alt.Scale(domain=["Recommended", "Other"], range=[VOLT, dim])),
        tooltip=[alt.Tooltip("start:T", title="From", format="%a %H:%M"),
                 alt.Tooltip("value:Q", title=title, format=".1f"), alt.Tooltip("tag:N", title="")],
    )
    now_line = alt.Chart(alt.Data(values=[{"t": uk_iso(now)}])).mark_rule(
        color="#FFFFFF", strokeDash=[4, 4], opacity=0.7).encode(x="t:T")
    band = alt.Chart(alt.Data(values=[{"a": uk_iso(best.start), "b": uk_iso(best.end)}])) \
        .mark_rect(color=VOLT, opacity=0.16).encode(x="a:T", x2="b:T")  # full-height highlight
    return (band + chart + now_line).properties(height=230, background="transparent") \
        .configure_view(strokeWidth=0) \
        .configure_axis(labelColor=MUTED, titleColor=MUTED, gridColor="rgba(255,255,255,0.06)",
                        domainColor="rgba(255,255,255,0.15)", tickColor="rgba(255,255,255,0.15)")


html('<div class="step">The forecast · bright bars are your best window, the dashed line is now</div>')
tab_price, tab_carbon = st.tabs(["💷 Price", "🌱 Carbon"])
with tab_price:
    st.altair_chart(bars("price", "p/kWh", "#7A5C26"), width="stretch", theme=None)
with tab_carbon:
    st.altair_chart(bars("carbon", "gCO₂/kWh", "#24604A"), width="stretch", theme=None)

if plan.alternatives:
    chips = "".join(f'<span class="chip">{uk_time(w.start, True)}</span>' for w in plan.alternatives)
    html(f'<div class="step">Can\'t do then? Other good start times</div><div class="chips">{chips}</div>')

html("""
<div class="card"><h4>Make it a habit</h4>
<p>Pick something you already do every day, like putting the kettle on in the evening.
<b>After that, open Offpeak.</b> It takes ten seconds, and the "I've set it" button is your reward.</p>
<p class="hint">Tip: bookmark this page. It remembers your postcode and appliance.</p></div>""")

st.caption(
    "Prices are Agile Octopus unit rates including VAT for your region; they only help you save "
    "money if you're on a half-hourly tariff. Tomorrow's prices appear around 4pm. Carbon figures "
    "are National Grid ESO regional forecasts and apply to everyone. Appliance energy figures are estimates."
)
