"""Servicio FastAPI de clasificación de señales usando DeepSeek."""
import json
import logging
import os
import sys

from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from openai import OpenAI

from classifier.asset_normalizer import normalize_asset
from classifier.prompt import SYSTEM_PROMPT

load_dotenv(Path(__file__).resolve().parent.parent.parent / ".env")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(name)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)

DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")
DEEPSEEK_BASE_URL = os.environ.get("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
DEEPSEEK_MODEL = os.environ.get("DEEPSEEK_MODEL", "deepseek-chat")

if not DEEPSEEK_API_KEY:
    logger.warning("DEEPSEEK_API_KEY no configurada — el servicio no podrá clasificar señales")

client = OpenAI(api_key=DEEPSEEK_API_KEY, base_url=DEEPSEEK_BASE_URL)

app = FastAPI(title="Signal Classifier", version="1.0.0")


class ClassifyRequest(BaseModel):
    text: str


class SignalPayload(BaseModel):
    asset: str
    direction: str
    expiry_seconds: int = 60
    confidence: float = 0.0
    comment: str | None = None
    entry_time: str | None = None
    utc_offset: int | None = None
    max_martingale: int = 0


class ClassifyResponse(BaseModel):
    is_signal: bool
    signal: SignalPayload | None = None


def _parse_response(raw: str) -> dict:
    """Intenta parsear la respuesta del LLM como JSON."""
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        lines = cleaned.split("\n")
        lines = [l for l in lines if not l.strip().startswith("```")]
        cleaned = "\n".join(lines)
    return json.loads(cleaned)


@app.post("/classify", response_model=ClassifyResponse)
async def classify(request: ClassifyRequest):
    if not DEEPSEEK_API_KEY:
        raise HTTPException(status_code=503, detail="DEEPSEEK_API_KEY no configurada")

    if not request.text.strip():
        return ClassifyResponse(is_signal=False)

    try:
        response = client.chat.completions.create(
            model=DEEPSEEK_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": request.text},
            ],
            temperature=0.1,
            max_tokens=500,
        )
        raw_content = response.choices[0].message.content or ""
        logger.info("DeepSeek raw response: %s", raw_content[:200])
    except Exception as exc:
        logger.error("Error llamando a DeepSeek: %s", exc)
        return ClassifyResponse(is_signal=False)

    try:
        data = _parse_response(raw_content)
    except (json.JSONDecodeError, ValueError) as exc:
        logger.warning("No se pudo parsear respuesta de DeepSeek: %s — raw: %s", exc, raw_content[:200])
        return ClassifyResponse(is_signal=False)

    is_signal = data.get("is_signal", False)
    if not is_signal:
        return ClassifyResponse(is_signal=False)

    signal_data = data.get("signal")
    if not signal_data or not isinstance(signal_data, dict):
        return ClassifyResponse(is_signal=False)

    try:
        raw_asset = signal_data.get("asset", "")
        normalized = normalize_asset(raw_asset)
        if normalized is None:
            logger.info("Asset descartado por normalizer: '%s'", raw_asset)
            return ClassifyResponse(is_signal=False)

        if normalized != raw_asset:
            logger.info("Asset normalizado: '%s' → '%s'", raw_asset, normalized)

        signal = SignalPayload(
            asset=normalized,
            direction=signal_data.get("direction", ""),
            expiry_seconds=int(signal_data.get("expiry_seconds", 60)),
            confidence=float(signal_data.get("confidence", 0)),
            comment=signal_data.get("comment"),
            entry_time=signal_data.get("entry_time"),
            utc_offset=int(signal_data["utc_offset"]) if signal_data.get("utc_offset") is not None else None,
            max_martingale=int(signal_data.get("max_martingale", 0)),
        )
    except (TypeError, ValueError):
        return ClassifyResponse(is_signal=False)

    if signal.direction not in ("call", "put"):
        return ClassifyResponse(is_signal=False)

    return ClassifyResponse(is_signal=True, signal=signal)


@app.get("/health")
async def health():
    return {"status": "ok", "model": DEEPSEEK_MODEL, "api_configured": bool(DEEPSEEK_API_KEY)}
