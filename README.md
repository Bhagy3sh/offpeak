# ⚡ Offpeak

**Find the cheapest and greenest time to run your washing machine, dishwasher, tumble dryer or electric car charger in the UK.**

Live app: _add your Streamlit link here_

<!-- Add a screenshot: save it as docs/screenshot.png and uncomment the next line. -->
<!-- ![Offpeak web app](docs/screenshot.png) -->

## The problem

Electricity in Great Britain changes price and carbon intensity every half hour. On a tariff like Agile Octopus, the same wash can cost 30p at 6pm and almost nothing at 3am, and on windy nights the electricity is much cleaner. The data is public, but nobody checks two APIs before running the dishwasher.

Offpeak does it for you. Enter your postcode and appliance, and it tells you when to start.

## What it does

- Looks up your region from your postcode.
- Fetches live half-hourly **Agile Octopus prices** and the **National Grid carbon intensity forecast** for your region.
- Finds the best continuous window for your appliance's run time, optimising for **lowest cost**, **lowest carbon**, or **a balance of both**.
- Shows how much you save and how much carbon you avoid compared with starting now.
- Works as a **web app**, a **command-line tool**, and a **daily Telegram message**.

## Run it yourself

You need **Python 3.10 or newer**, **Git**, and an internet connection (for live prices). No API keys or accounts are needed to run the app.

### 1. Get the code

```
git clone https://github.com/Bhagy3sh/offpeak.git
cd offpeak
```

(If the repository is private, you need to be signed in to GitHub with access to it.)

### 2. Create a virtual environment and install the packages

A virtual environment (`.venv`) keeps this project's packages separate from the rest of your computer.

Windows (PowerShell):

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

macOS or Linux:

```
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

### 3. Start the web app

Windows:

```
.venv\Scripts\streamlit run app.py
```

macOS or Linux:

```
.venv/bin/streamlit run app.py
```

Your browser should open at <http://localhost:8501>. If it doesn't, open that address yourself. Pick an appliance, type your postcode, choose cheapest, greenest or balanced, and the page shows the best time to start. Press `Ctrl+C` in the terminal to stop it.

Tip: the app remembers your choices in the address, so you can bookmark something like `http://localhost:8501/?pc=SW1A+1AA&a=ev` (`pc` is the postcode; `a` is `washing-machine`, `dishwasher`, `tumble-dryer` or `ev`).

### 4. Or use the command line

Windows (on macOS/Linux use `.venv/bin/python` instead of `.venv\Scripts\python`):

```
.venv\Scripts\python -m offpeak --postcode "SW1A 1AA" --appliance washing-machine
.venv\Scripts\python -m offpeak --postcode "M1 1AE" --appliance ev --objective carbon --finish-by 07:00
```

Options: `--appliance {washing-machine,dishwasher,tumble-dryer,ev}`, `--kwh`, `--hours`, `--objective {price,carbon,balanced}`, `--finish-by HH:MM` (UK time), `--telegram`.

### 5. Run the tests

They use made-up data, so they need no internet:

```
.venv\Scripts\python -m pytest -q
```

### If something goes wrong

| Problem | What to try |
|---|---|
| `python` is not recognised | Install Python from [python.org](https://www.python.org/downloads/) and tick "Add python.exe to PATH". On macOS/Linux try `python3`. |
| `streamlit` is not recognised | Run it through the virtual environment as shown above (`.venv\Scripts\streamlit ...`), not just `streamlit`. |
| "doesn't look like a full UK postcode" | Use the full postcode, for example `SW1A 1AA`, not just `SW1A`. |
| "Live data is unavailable" or "Couldn't fetch" | You may be offline, or one of the two data sources is down. Wait a minute and try again. |
| `CERTIFICATE_VERIFY_FAILED` | Make sure you ran step 2; the `truststore` package it installs fixes this on school and work networks. |
| Odd symbols in the Windows terminal | Run `$env:PYTHONIOENCODING = "utf-8"` first. |
| "No suitable time found" | The run is longer than the price data available (tomorrow's prices appear around 4pm). Try a shorter run time or a later `--finish-by`. |

For a guided tour of how the code works, open [docs/knowledge-base.html](docs/knowledge-base.html) in a browser.

## Daily Telegram message

A GitHub Actions workflow ([.github/workflows/daily-telegram.yml](.github/workflows/daily-telegram.yml)) runs every evening after tomorrow's prices are published and sends the best time to Telegram. Setup steps are at the top of that file. The bot token is stored as a GitHub secret, never in the code.

## How it works

| File | Job |
|---|---|
| `offpeak/sources.py` | Talks to the two APIs. The only code that uses the internet. |
| `offpeak/planner.py` | Pure logic: joins prices and carbon into half-hour slots, finds every possible window, ranks them. |
| `offpeak/appliances.py` | Typical energy use and run time for each appliance. |
| `offpeak/cli.py` | Command-line tool. |
| `offpeak/notify.py` | Sends the result on Telegram. |
| `offpeak/reminder.py` | Builds a calendar reminder (`.ics` file) for the best start time. |
| `app.py` | Streamlit web app: dark theme, big "start at" time, charts, calendar reminder. |
| `.streamlit/config.toml` | Web app colour theme. |
| `tests/` | Tests using made-up data, so they run without the internet. |

Keeping the network code separate from the planning logic means the logic can be tested with made-up data.

## Data sources

Both are free and need no API key.

- [Octopus Energy API](https://developer.octopus.energy/): Agile half-hourly unit rates, including VAT.
- [Carbon Intensity API](https://carbonintensity.org.uk/) by National Grid ESO: regional 48-hour carbon forecast.

## Limitations

- **Money savings only apply to people on Agile Octopus** or a similar half-hourly tariff. The carbon advice is useful to everyone.
- **Tomorrow's prices appear around 4pm UK time**, so late at night the planner can only see a few hours of prices. Carbon forecasts go 48 hours ahead.
- **Great Britain only.** Northern Ireland has a separate electricity grid and isn't covered by either data source.
- **Appliance energy figures are estimates.** You can change them.
- The carbon figures are **forecasts**, not measurements.
