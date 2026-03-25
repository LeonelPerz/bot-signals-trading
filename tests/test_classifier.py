"""Tests unitarios: servicio clasificador de señales."""
import os
import sys
import json
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from classifier.prompt import SYSTEM_PROMPT


def test_system_prompt_has_key_instructions():
    assert "call" in SYSTEM_PROMPT
    assert "put" in SYSTEM_PROMPT
    assert "is_signal" in SYSTEM_PROMPT
    assert "confidence" in SYSTEM_PROMPT
    assert "JSON" in SYSTEM_PROMPT


class TestParseResponse:
    def test_valid_json(self):
        from classifier.app import _parse_response

        raw = '{"is_signal": true, "signal": {"asset": "EURUSD", "direction": "call", "expiry_seconds": 60, "confidence": 0.9}}'
        result = _parse_response(raw)
        assert result["is_signal"] is True
        assert result["signal"]["asset"] == "EURUSD"

    def test_json_with_backticks(self):
        from classifier.app import _parse_response

        raw = '```json\n{"is_signal": false}\n```'
        result = _parse_response(raw)
        assert result["is_signal"] is False

    def test_invalid_json_raises(self):
        from classifier.app import _parse_response

        with pytest.raises(json.JSONDecodeError):
            _parse_response("not json at all")


class TestClassifyEndpoint:
    @pytest.fixture
    def test_client(self):
        os.environ.setdefault("DEEPSEEK_API_KEY", "test-key")
        from classifier.app import app
        from fastapi.testclient import TestClient

        return TestClient(app)

    def test_health(self, test_client):
        r = test_client.get("/health")
        assert r.status_code == 200
        data = r.json()
        assert data["status"] == "ok"
        assert "model" in data

    @patch("classifier.app.client")
    def test_classify_signal(self, mock_openai_client, test_client):
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps({
            "is_signal": True,
            "signal": {
                "asset": "EURUSD",
                "direction": "call",
                "expiry_seconds": 60,
                "confidence": 0.92,
                "comment": "señal clara"
            }
        })
        mock_openai_client.chat.completions.create.return_value = mock_response

        r = test_client.post("/classify", json={"text": "BUY EUR/USD 1m"})
        assert r.status_code == 200
        data = r.json()
        assert data["is_signal"] is True
        assert data["signal"]["asset"] == "EURUSD"
        assert data["signal"]["direction"] == "call"
        assert data["signal"]["confidence"] == 0.92

    @patch("classifier.app.client")
    def test_classify_no_signal(self, mock_openai_client, test_client):
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = '{"is_signal": false}'
        mock_openai_client.chat.completions.create.return_value = mock_response

        r = test_client.post("/classify", json={"text": "Hola grupo, buen día!"})
        assert r.status_code == 200
        data = r.json()
        assert data["is_signal"] is False

    @patch("classifier.app.client")
    def test_classify_api_error(self, mock_openai_client, test_client):
        mock_openai_client.chat.completions.create.side_effect = Exception("API down")

        r = test_client.post("/classify", json={"text": "BUY EURUSD"})
        assert r.status_code == 200
        data = r.json()
        assert data["is_signal"] is False

    def test_classify_empty_text(self, test_client):
        r = test_client.post("/classify", json={"text": ""})
        assert r.status_code == 200
        data = r.json()
        assert data["is_signal"] is False

    @patch("classifier.app.client")
    def test_classify_invalid_direction_rejected(self, mock_openai_client, test_client):
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps({
            "is_signal": True,
            "signal": {"asset": "EURUSD", "direction": "buy", "expiry_seconds": 60, "confidence": 0.8}
        })
        mock_openai_client.chat.completions.create.return_value = mock_response

        r = test_client.post("/classify", json={"text": "buy eurusd"})
        assert r.status_code == 200
        data = r.json()
        assert data["is_signal"] is False

    @patch("classifier.app.client")
    def test_classify_put_signal(self, mock_openai_client, test_client):
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps({
            "is_signal": True,
            "signal": {"asset": "GBPJPY", "direction": "put", "expiry_seconds": 300, "confidence": 0.85}
        })
        mock_openai_client.chat.completions.create.return_value = mock_response

        r = test_client.post("/classify", json={"text": "SELL GBP/JPY 5m"})
        assert r.status_code == 200
        data = r.json()
        assert data["is_signal"] is True
        assert data["signal"]["direction"] == "put"
        assert data["signal"]["expiry_seconds"] == 300
