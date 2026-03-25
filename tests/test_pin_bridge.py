"""Tests unitarios: pin_bridge — monkey-patch de Login.awaiting_pin."""
import os
import sys
from types import ModuleType
from unittest.mock import MagicMock, AsyncMock, patch

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

# Mock pyquotex before importing pin_bridge
_pyquotex = ModuleType("pyquotex")
_http = ModuleType("pyquotex.http")
_login = ModuleType("pyquotex.http.login")


class _FakeLogin:
    awaiting_pin = None


_login.Login = _FakeLogin
_http.login = _login
_pyquotex.http = _http

sys.modules["pyquotex"] = _pyquotex
sys.modules["pyquotex.http"] = _http
sys.modules["pyquotex.http.login"] = _login

import broker.pin_bridge as pin_bridge
from broker.pin_manager import PinManager


@pytest.fixture(autouse=True)
def reset_bridge():
    pin_bridge._installed = False
    pin_bridge._pin_manager = None
    _FakeLogin.awaiting_pin = None
    sys.modules["pyquotex.http.login"] = _login
    yield


@pytest.fixture()
def manager(tmp_path):
    return PinManager(pin_file=str(tmp_path / "pin.json"))


def test_install_patches_login(manager):
    pin_bridge.install(manager)
    assert _FakeLogin.awaiting_pin is not None
    assert pin_bridge._installed is True


def test_install_is_idempotent(manager):
    pin_bridge.install(manager)
    first_ref = _FakeLogin.awaiting_pin
    pin_bridge.install(manager)
    assert _FakeLogin.awaiting_pin is first_ref


@pytest.mark.asyncio
async def test_patched_awaiting_pin_sends_code(manager, monkeypatch):
    import broker.pin_manager as pm
    monkeypatch.setattr(pm, "POLL_INTERVAL", 0.1)

    pin_bridge.install(manager)

    mock_self = MagicMock()
    mock_self.full_url = "https://qxbroker.com/es"
    mock_self.headers = {}
    mock_self.send_request = MagicMock()

    data = {"email": "test@test.com", "password": "pass"}

    async def _submit_later():
        await asyncio.sleep(0.3)
        manager.submit_pin("123456")

    import asyncio
    asyncio.create_task(_submit_later())
    await pin_bridge._patched_awaiting_pin(mock_self, data, "Ingrese PIN:")

    assert data["code"] == "123456"
    assert data["keep_code"] == 1
    mock_self.send_request.assert_called_once()
    assert manager.get_status()["status"] == "idle"


@pytest.mark.asyncio
async def test_patched_awaiting_pin_raises_on_timeout(manager, monkeypatch):
    import broker.pin_manager as pm
    monkeypatch.setattr(pm, "POLL_INTERVAL", 0.1)
    monkeypatch.setattr(pm, "PIN_TIMEOUT", 0.3)

    pin_bridge.install(manager)

    mock_self = MagicMock()
    mock_self.full_url = "https://qxbroker.com/es"
    mock_self.headers = {}
    data = {}

    with pytest.raises(ConnectionError, match="timeout"):
        await pin_bridge._patched_awaiting_pin(mock_self, data, "PIN:")
