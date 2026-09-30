# Offpeak: status and remaining blockers

## Where the project stands

The core product works end to end with live data.

| Part | Status |
|---|---|
| Live data (Octopus Agile prices, National Grid carbon forecast) | ✅ Working, no API keys needed |
| Planner (cheapest / greenest / balanced time) | ✅ Working |
| Command-line tool | ✅ Every option tested with live data |
| Web app (Streamlit) | ✅ Tested in a browser: recommendation, savings, both charts, all controls, invalid postcode message |
| Automated tests | ✅ 22 passing, plus a GitHub Actions workflow that runs them on every push |
| Telegram message sending | ⚠️ Code tested with a fake Telegram; still needs one real test with your bot token |
| Online deployment | ❌ Blocked (needs your accounts) |
| Daily scheduled messages | ⚠️ Workflow written (`.github/workflows/daily-telegram.yml`); needs GitHub + Telegram secrets |
| README | ✅ Written; add your live link and a screenshot |
| Real users and savings tracking | ❌ Not started |

## Remaining blockers (these need you)

### 1. Deployment needs your accounts
Claude can't create accounts or sign in for you.

**What to do:**
1. Create a free GitHub account and push the project to a new repository. Don't upload `.venv`; `.gitignore` already excludes it.
2. Create a free Streamlit Community Cloud account, sign in with GitHub, and deploy `app.py` from your repository.
3. Put the public link on your CV and README.

AWS also works and looks good for Amazon, but it's more setup. Start with Streamlit Community Cloud and move later if you want.

### 2. Telegram needs your bot token
The sending code exists, but it can't be tested without a real bot.

**What to do:**
1. In Telegram, message **@BotFather**, send `/newbot`, and copy the token.
2. Send any message to your new bot, then open `https://api.telegram.org/bot<TOKEN>/getUpdates` and copy the `chat` → `id` number.
3. Set two environment variables, then run with `--telegram`:
   ```
   $env:OFFPEAK_TELEGRAM_TOKEN = "your-token"
   $env:OFFPEAK_TELEGRAM_CHAT_ID = "your-chat-id"
   .venv\Scripts\python -m offpeak --postcode "YOUR POSTCODE" --telegram
   ```
Never put the token in code or on GitHub. Anyone with it can control your bot.

### 3. Daily messages need somewhere that runs every day
Your laptop is off at night, so scheduling on it is unreliable.

The workflow is already written: `.github/workflows/daily-telegram.yml` runs every day at 17:00 UTC (6pm in summer, 5pm in winter), after tomorrow's prices are published.

**What to do (after blockers 1 and 2):**
1. In your GitHub repository, go to **Settings → Secrets and variables → Actions**.
2. Under **Secrets**, add `OFFPEAK_TELEGRAM_TOKEN` and `OFFPEAK_TELEGRAM_CHAT_ID`.
3. Under **Variables**, add `OFFPEAK_POSTCODE` (and optionally `OFFPEAK_APPLIANCE`, e.g. `ev`).
4. Go to **Actions → Daily Telegram → Run workflow** to test it straight away.

### 4. Real users
The strongest CV line is real usage ("12 households use it; average saving £X/month"), and only you can find those people.

**What to do:** ask 3–5 people to try the web app, preferably someone on Agile Octopus or with an electric car. Write down their feedback and what you changed because of it. These are your interview stories.

## Limitations to state honestly in the README

- **Money savings only apply to people on Agile Octopus** or a similar half-hourly tariff. The carbon advice is useful to everyone.
- **Tomorrow's prices appear around 4pm UK time**, so late at night the planner can only see a few hours of prices. Carbon forecasts go 48 hours ahead.
- **Great Britain only.** Northern Ireland has a separate electricity grid and isn't covered by either data source.
- **Appliance energy figures are estimates.** Users can change them.
- The carbon figures are **forecasts**, not measurements.

## Problems hit during development (all resolved)

These make good "what went wrong and how did you fix it" interview answers.

| Problem | Cause | Fix |
|---|---|---|
| `CERTIFICATE_VERIFY_FAILED` on every request | Python's `requests` uses its own certificate list, not the Windows one; networks that inspect HTTPS traffic break it | Added `truststore` so Python uses the Windows certificate store |
| Charts crashed: `DLL load failed ... filename too long` | The chart library loaded `pyarrow` from a folder path longer than Windows' 260-character limit | Chart data is now passed as plain lists, so `pyarrow` isn't needed |
| Crash when using `--telegram` without a token | Error wasn't caught | Now prints a clear message instead |
| `--finish-by 7am` or `--kwh -2` crashed or gave nonsense | No input validation | Clear error messages for invalid values |
| Output said "Saves 0p" | Tiny savings were rounded to zero | Savings under 0.5p aren't shown |
| Cost silently missing when the best time was after the published prices | Not handled | Shows "price not published yet" |
| Custom `--kwh`/`--hours` still showed the preset's name | Label not updated | Label now shows the custom values |
| A network error while sending to Telegram would print the bot token | The `requests` error message includes the URL, and the token is part of the URL | The error is replaced with a message that doesn't include the URL, and a test checks the token isn't shown |

## Next steps, in order

1. Run it yourself (see `README.md`).
2. Push to GitHub and deploy on Streamlit Community Cloud (blocker 1). Check the **Tests** tab under Actions goes green.
3. Take a screenshot of the web app, save it as `docs/screenshot.png`, and add it and the live link to the README.
4. Set up Telegram (blocker 2), then add the secrets for the daily schedule (blocker 3).
5. Get 3–5 real users (blocker 4) and record their feedback and savings.
6. Optional: an MCP server so AI assistants can use the planner.
