"""Tests unitarios: endpoints /api/auth — estado PIN y envío de código."""
import json
import os
import sys
from unittest.mock import patch

import pytest
from httpx import ASGITransport, AsyncClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))


@pytest.fixture()
def pin_file(tmp_path):
    return str(tmp_path / "pin_request.json")


@pytest.fixture()
def app(pin_file):
    """Crea app de test con PinManager apuntando a archivo temporal."""
    from broker.pin_manager import PinManager

    test_manager = PinManager(pin_file=pin_file)

    with patch("api.routes.auth._pin_manager", test_manager):
        from api.app import app as _app
        yield _app, test_manager


@pytest.fixture()
async def client(app):
    _app, _ = app
    transport = ASGITransport(app=_app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.mark.asyncio
async def test_status_idle_when_no_request(client):
    resp = await client.get("/api/auth/status")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "idle"
    assert data["message"] is None


@pytest.mark.asyncio
async def test_status_waiting_after_request(app, client):
    _, manager = app
    manager.request_pin("Ingrese el PIN")
    resp = await client.get("/api/auth/status")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "waiting_for_pin"
    assert data["message"] == "Ingrese el PIN"
    assert data["requested_at"] is not None


@pytest.mark.asyncio
async def test_submit_pin_success(app, client):
    _, manager = app
    manager.request_pin("test")
    resp = await client.post("/api/auth/pin", json={"code": "482916"})
    assert resp.status_code == 200
    assert resp.json()["success"] is True
    assert manager.get_status()["status"] == "submitted"
    assert manager.get_status()["code"] == "482916"


@pytest.mark.asyncio
async def test_submit_pin_invalid_code(client):
    resp = await client.post("/api/auth/pin", json={"code": "abc"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is False
    assert "inválido" in data["error"].lower() or "invalido" in data["error"].lower()


@pytest.mark.asyncio
async def test_submit_pin_no_pending_request(client):
    resp = await client.post("/api/auth/pin", json={"code": "123456"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is False
    assert "pendiente" in data["error"].lower()
