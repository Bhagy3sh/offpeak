"""Telegram tests. requests.post is replaced with a fake, so nothing is really sent."""

import pytest
import requests

from offpeak import notify


class FakeResponse:
    def __init__(self, ok, text=""):
        self.ok = ok
        self.text = text


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("OFFPEAK_TELEGRAM_TOKEN", "123:SECRET")
    monkeypatch.setenv("OFFPEAK_TELEGRAM_CHAT_ID", "42")


def test_missing_settings_give_clear_error(monkeypatch):
    monkeypatch.delenv("OFFPEAK_TELEGRAM_TOKEN", raising=False)
    monkeypatch.delenv("OFFPEAK_TELEGRAM_CHAT_ID", raising=False)
    with pytest.raises(RuntimeError, match="OFFPEAK_TELEGRAM_TOKEN"):
        notify.send_telegram("hi")


def test_sends_text_to_chat(env, monkeypatch):
    calls = []
    monkeypatch.setattr(notify.requests, "post",
                        lambda url, json, timeout: calls.append((url, json)) or FakeResponse(True))
    notify.send_telegram("Start at 02:00")
    assert calls == [("https://api.telegram.org/bot123:SECRET/sendMessage",
                      {"chat_id": "42", "text": "Start at 02:00"})]


def test_rejected_message_raises(env, monkeypatch):
    monkeypatch.setattr(notify.requests, "post",
                        lambda *a, **k: FakeResponse(False, "chat not found"))
    with pytest.raises(RuntimeError, match="chat not found"):
        notify.send_telegram("hi")


def test_network_error_does_not_leak_token(env, monkeypatch):
    def fail(*a, **k):
        raise requests.ConnectionError("Max retries exceeded with url: /bot123:SECRET/sendMessage")
    monkeypatch.setattr(notify.requests, "post", fail)
    with pytest.raises(RuntimeError) as info:
        notify.send_telegram("hi")
    assert "SECRET" not in str(info.value)
