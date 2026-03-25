"""Tests unitarios: config (load y validación)."""
import os
import sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))


@pytest.fixture(autouse=True)
def _block_dotenv(monkeypatch):
    """Evitar que load_config lea .env real — los tests controlan env explícitamente."""
    monkeypatch.setattr("pathlib.Path.exists", lambda self: False if self.name == ".env" else type(self).exists(self))


def _set_minimal_env(monkeypatch):
    monkeypatch.setenv("TELEGRAM_API_ID", "12345678")
    monkeypatch.setenv("TELEGRAM_API_HASH", "abcdef1234567890abcdef1234567890")
    monkeypatch.setenv("TELEGRAM_PHONE", "+5491100000000")
    monkeypatch.setenv("TELEGRAM_SOURCE_IDS", "-100123,-100456")
    monkeypatch.setenv("IA_API_URL", "http://localhost/classify")
    monkeypatch.setenv("IA_API_KEY", "")
    monkeypatch.setenv("CONFIDENCE_THRESHOLD", "0.7")
    monkeypatch.setenv("TRADE_AMOUNT", "10.0")
    monkeypatch.setenv("DEMO_ONLY", "true")
    monkeypatch.setenv("EXECUTION_ENABLED", "false")
    monkeypatch.setenv("QUOTEX_EMAIL", "")
    monkeypatch.setenv("QUOTEX_PASSWORD", "")


def test_load_config_ok(monkeypatch):
    _set_minimal_env(monkeypatch)
    from config import load_config

    cfg = load_config()
    assert cfg.telegram_api_id == 12345678
    assert cfg.telegram_api_hash == "abcdef1234567890abcdef1234567890"
    assert cfg.telegram_phone == "+5491100000000"
    assert cfg.telegram_source_ids == [-100123, -100456]
    assert cfg.confidence_threshold == 0.7
    assert cfg.trade_amount == 10.0
    assert cfg.demo_only is True
    assert cfg.execution_enabled is False


def test_load_config_missing_api_id(monkeypatch):
    _set_minimal_env(monkeypatch)
    monkeypatch.delenv("TELEGRAM_API_ID")
    from config import load_config

    with pytest.raises(SystemExit) as exc:
        load_config()
    assert "TELEGRAM_API_ID" in str(exc.value)


def test_load_config_missing_quotex_when_exec_enabled(monkeypatch):
    _set_minimal_env(monkeypatch)
    monkeypatch.setenv("EXECUTION_ENABLED", "true")
    from config import load_config

    with pytest.raises(SystemExit) as exc:
        load_config()
    assert "QUOTEX_EMAIL" in str(exc.value)


def test_quotex_headless_default(monkeypatch):
    _set_minimal_env(monkeypatch)
    from config import load_config

    cfg = load_config()
    assert cfg.quotex_headless is True
    assert cfg.quotex_otc_fallback is True


def test_quotex_headless_false(monkeypatch):
    _set_minimal_env(monkeypatch)
    monkeypatch.setenv("QUOTEX_HEADLESS", "false")
    monkeypatch.setenv("QUOTEX_OTC_FALLBACK", "false")
    from config import load_config

    cfg = load_config()
    assert cfg.quotex_headless is False
    assert cfg.quotex_otc_fallback is False
