# Offpeak

Tells UK households the cheapest and greenest time to run an appliance (washing machine, dishwasher, tumble dryer, electric car), using live half-hourly electricity prices and carbon forecasts.

Built by a final-year high school student as a portfolio project for degree apprenticeship applications (e.g. Amazon). The goal is a small, finished product with real users, not a large codebase. Keep changes simple and explainable: the author must be able to explain every line in an interview.

## Commands

Run from the project root on Windows (PowerShell):

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest -q                                     # tests, no network needed
.venv\Scripts\python -m offpeak --postcode "SW1A 1AA" --appliance washing-machine
.venv\Scripts\python -m offpeak --postcode "M1 1AE" --appliance ev --objective carbon --finish-by 07:00
.venv\Scripts\streamlit run app.py                                    # web app
```

CLI options: `--appliance {washing-machine,dishwasher,tumble-dryer,ev}`, `--kwh`, `--hours`, `--objective {price,carbon,balanced}`, `--finish-by HH:MM` (UK time), `--telegram`.

If output with symbols fails in a Windows terminal, set `PYTHONIOENCODING=utf-8`.

## Layout

- `offpeak/sources.py`: API clients. The only module that touches the network. Raises `DataSourceError` on any failure; `ValueError` for bad postcodes.
- `offpeak/planner.py`: pure logic, no network. `Slot` (one half hour), `Window` (a run of slots), `merge`, `candidate_windows`, `rank`, `make_plan`, `summary`.
- `offpeak/appliances.py`: appliance presets (energy per run, run time). These are rough estimates and users can override them.
- `offpeak/cli.py` / `__main__.py`: command line entry point.
- `offpeak/reminder.py`: builds a calendar reminder (.ics) for the best start time. Pure logic.
- `offpeak/notify.py`: sends the summary via the Telegram Bot API using plain `requests`.
- `app.py`: Streamlit web app with a dark "energy" theme (CSS in the `CSS` string, colours in `.streamlit/config.toml`) and Altair charts. Caches API data for 15 minutes. Designed around BJ Fogg's B=MAP model: ability (two taps, postcode and appliance remembered in the URL, delay-start advice), motivation ("right now" signal, yearly estimate), prompt (calendar reminder), celebration ("I've set it" button). Keep yearly figures labelled as estimates.
- `tests/test_planner.py`: pytest tests using synthetic slots. `tests/test_ui_helpers.py`: day labels, countdown, price level and .ics tests. `tests/test_notify.py`: Telegram tests with a fake `requests.post`.
- `.github/workflows/`: `tests.yml` runs pytest on push; `daily-telegram.yml` sends the plan at 17:00 UTC using repo secrets/variables.
- `README.md`: public project description.

## Data sources (both free, no API key)

- **Octopus Energy API** (`https://api.octopus.energy/v1`)
  - Postcode to region letter: `/industry/grid-supply-points/?postcode=...` returns `group_id` like `"_C"` (London).
  - Current Agile product is discovered from `/products/` (fallback `AGILE-24-10-01`). Tariff code format: `E-1R-{product}-{region}`.
  - Unit rates: `.../standard-unit-rates/?period_from=&period_to=`. Use `value_inc_vat` (pence/kWh). Results come newest first.
  - Tomorrow's prices are published around 4pm UK time, so the planning horizon is often only a few hours late at night. Prices can be negative.
- **Carbon Intensity API** (`https://api.carbonintensity.org.uk`)
  - `/regional/intensity/{from}/fw48h/postcode/{outward}` takes only the outward code (`SW1A`, not `SW1A 1AA`). Returns `intensity.forecast` in gCO2/kWh. The response `data` is sometimes a list, sometimes an object; `carbon_forecast` handles both.

## Conventions

- All datetimes are timezone-aware UTC internally. Convert to `Europe/London` only for display (`planner.uk_time`). Never use naive datetimes, and remember BST/GMT changes.
- Slots are exactly 30 minutes; windows must be contiguous with no gaps and no missing values needed by the objective.
- Keep `planner.py` free of network calls so it stays easy to test. Add a test for every behaviour change.
- User-facing text is plain English, in pence and pounds, UK time. Be honest: savings only apply to people on a half-hourly tariff like Agile; carbon advice applies to everyone.
- `truststore` makes `requests` use the Windows certificate store, which fixes SSL errors on school or office networks.
- Never commit secrets. Telegram uses env vars `OFFPEAK_TELEGRAM_TOKEN` and `OFFPEAK_TELEGRAM_CHAT_ID`.

## Status and next steps

Done: data clients, planner, CLI (all options tested live), Streamlit app (tested in a browser), Telegram sending code (tested with a fake, not yet with a real token), README, GitHub Actions workflows (not yet run on GitHub), 36 passing tests. See `REMAINING_BLOCKERS.md` for what needs the author's accounts or input.

Charts in `app.py` pass data to Altair as plain lists on purpose: DataFrames make Altair load `pyarrow`, which failed on Windows with a too-long path. Don't switch back to DataFrames.

Next, roughly in order:
1. Run it on the author's own machine.
2. Push to GitHub, deploy the Streamlit app (Streamlit Community Cloud or AWS free tier), add the live link and a screenshot to the README.
3. Add Telegram secrets so the daily workflow runs.
4. Get 5 real users, collect feedback, and track savings so the CV can say "users saved £X/month".
5. Optional: an MCP server exposing the planner to AI assistants.
