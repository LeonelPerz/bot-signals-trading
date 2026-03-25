"""Tests unitarios: PinManager — estado de PIN via archivo JSON."""
import asyncio
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from broker.pin_manager import PinManager


@pytest.fixture()
def pin_file(tmp_path):
    return str(tmp_path / "pin_request.json")


@pytest.fixture()
def manager(pin_file):
    return PinManager(pin_file=pin_file)


def test_get_status_idle_when_no_file(manager):
    assert manager.get_status() == {"status": "idle"}


def test_request_pin_writes_waiting(manager, pin_file):
    manager.request_pin("Ingrese el PIN enviado a su email")
    state = json.loads(open(pin_file).read())
    assert state["status"] == "waiting_for_pin"
    assert state["message"] == "Ingrese el PIN enviado a su email"
    assert "requested_at" in state


def test_submit_pin_changes_status(manager):
    manager.request_pin("PIN requerido")
    result = manager.submit_pin("482916")
    assert result is True
    state = manager.get_status()
    assert state["status"] == "submitted"
    assert state["code"] == "482916"


def test_submit_pin_fails_when_idle(manager):
    result = manager.submit_pin("123456")
    assert result is False


def test_clear_resets_to_idle(manager):
    manager.request_pin("test")
    manager.clear()
    assert manager.get_status() == {"status": "idle"}


@pytest.mark.asyncio
async def test_wait_for_pin_returns_code(manager):
    manager.request_pin("test")

    async def _submit_later():
        await asyncio.sleep(0.3)
        manager.submit_pin("999888")

    asyncio.create_task(_submit_later())
    code = await manager.wait_for_pin(timeout=5)
    assert code == "999888"


@pytest.mark.asyncio
async def test_wait_for_pin_timeout_returns_none(manager, monkeypatch):
    import broker.pin_manager as pm
    monkeypatch.setattr(pm, "POLL_INTERVAL", 0.1)

    manager.request_pin("test")
    code = await manager.wait_for_pin(timeout=0.3)
    assert code is None
    assert manager.get_status()["status"] == "expired"


def test_atomic_write_creates_parent_dirs(tmp_path):
    nested = str(tmp_path / "deep" / "nested" / "pin.json")
    mgr = PinManager(pin_file=nested)
    mgr.request_pin("test")
    assert mgr.get_status()["status"] == "waiting_for_pin"
