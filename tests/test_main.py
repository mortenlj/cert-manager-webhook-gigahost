import logging
import logging.config
import signal

import pytest

from ibidem.gigahost_webhook import main
from ibidem.gigahost_webhook.logger import get_log_config


@pytest.fixture(autouse=True)
def isolate_main(monkeypatch):
    dict_config_calls = []
    monkeypatch.setattr(logging.config, "dictConfig", dict_config_calls.append)
    monkeypatch.setattr(signal, "signal", lambda signum, handler: None)
    return dict_config_calls


def test_main_startup_and_shutdown(monkeypatch, caplog, isolate_main):
    caplog.set_level(logging.INFO)
    monkeypatch.setattr("uvicorn.run", lambda **kwargs: None)

    assert main.main() == 0
    expected_log_level = logging.DEBUG if main.settings.debug else logging.INFO
    expected_log_format = "plain" if main.settings.debug else "json"
    assert isolate_main == [get_log_config(expected_log_format, expected_log_level)]
    assert any(
        r.levelno == logging.INFO and r.getMessage() == f"Starting {main.TITLE} with configuration {main.settings}"
        for r in caplog.records
    )
    assert any(r.levelno == logging.INFO and r.getMessage() == "Shutting down" for r in caplog.records)
    assert main.settings.gigahost_api_key.get_secret_value() not in caplog.text


def test_main_signal_exit(monkeypatch, caplog):
    caplog.set_level(logging.INFO)

    def raise_exit_on_signal(**kwargs):
        raise main.ExitOnSignal()

    monkeypatch.setattr("uvicorn.run", raise_exit_on_signal)

    assert main.main() == 0
    assert any(r.levelno == logging.INFO and r.getMessage() == "Shutting down" for r in caplog.records)


def test_main_fatal_exception(monkeypatch, caplog):
    caplog.set_level(logging.INFO)

    def raise_error(**kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr("uvicorn.run", raise_error)

    assert main.main() == 113
    assert any(
        r.levelno == logging.ERROR and r.getMessage() == "Unwanted exception" and r.exc_info is not None
        for r in caplog.records
    )
    assert any(r.levelno == logging.INFO and r.getMessage() == "Shutting down" for r in caplog.records)
