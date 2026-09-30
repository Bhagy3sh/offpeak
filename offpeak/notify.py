"""Send the plan as a Telegram message using the plain Bot API.

Setup (once):
  1. In Telegram, message @BotFather, send /newbot, and copy the token.
  2. Send any message to your new bot, then open
     https://api.telegram.org/bot<TOKEN>/getUpdates and copy "chat":{"id": ...}.
  3. Set the environment variables OFFPEAK_TELEGRAM_TOKEN and OFFPEAK_TELEGRAM_CHAT_ID.
Never commit the token to GitHub.
"""

import os

import requests


def send_telegram(text: str) -> None:
    token = os.environ.get("OFFPEAK_TELEGRAM_TOKEN")
    chat_id = os.environ.get("OFFPEAK_TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        raise RuntimeError(
            "Set OFFPEAK_TELEGRAM_TOKEN and OFFPEAK_TELEGRAM_CHAT_ID first (see offpeak/notify.py)."
        )
    try:
        resp = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": text},
            timeout=15,
        )
    except requests.RequestException as exc:
        # The error text contains the URL, which contains the token, so don't show it.
        raise RuntimeError(f"Could not reach Telegram ({type(exc).__name__}).") from None
    if not resp.ok:
        raise RuntimeError(f"Telegram rejected the message: {resp.text}")
