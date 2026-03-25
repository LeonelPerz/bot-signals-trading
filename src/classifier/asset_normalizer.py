"""Normaliza nombres de activos del clasificador a tickers válidos de Quotex.

Toda la lógica de mapeo vive aquí, no en el prompt del LLM.
"""
from __future__ import annotations

import logging
import re

logger = logging.getLogger(__name__)

# Valid Quotex assets (fetched 2026-03-14 via get_instruments)
VALID_ASSETS: frozenset[str] = frozenset({
    # forex
    "AUDCAD", "AUDCAD_otc", "AUDCHF", "AUDCHF_otc", "AUDJPY", "AUDJPY_otc",
    "AUDNZD_otc", "AUDUSD", "AUDUSD_otc", "CADCHF_otc", "CADJPY", "CADJPY_otc",
    "CHFJPY", "CHFJPY_otc", "EURAUD", "EURAUD_otc", "EURCAD", "EURCAD_otc",
    "EURCHF", "EURCHF_otc", "EURGBP", "EURGBP_otc", "EURJPY", "EURJPY_otc",
    "EURNZD_otc", "EURSGD_otc", "EURUSD", "EURUSD_otc", "GBPAUD", "GBPAUD_otc",
    "GBPCAD", "GBPCAD_otc", "GBPCHF", "GBPCHF_otc", "GBPJPY", "GBPJPY_otc",
    "GBPNZD_otc", "GBPUSD", "GBPUSD_otc", "NZDCAD_otc", "NZDCHF_otc",
    "NZDJPY_otc", "NZDUSD_otc", "USDCAD", "USDCAD_otc", "USDCHF", "USDCHF_otc",
    "USDJPY", "USDJPY_otc",
    # exotic
    "BRLUSD_otc", "USDARS_otc", "USDBDT_otc", "USDCOP_otc", "USDDZD_otc",
    "USDEGP_otc", "USDIDR_otc", "USDINR_otc", "USDMXN_otc", "USDNGN_otc",
    "USDPHP_otc", "USDPKR_otc", "USDZAR_otc",
    # crypto
    "ATOUSD_otc", "AVAUSD_otc", "AXSUSD_otc", "BCHUSD_otc", "BNBUSD_otc",
    "BTCUSD_otc", "DASUSD_otc", "DOTUSD_otc", "ETCUSD_otc", "ETHUSD_otc",
    "LINUSD_otc", "LTCUSD_otc", "SOLUSD_otc", "TONUSD_otc", "TRUUSD_otc",
    "XRPUSD_otc", "ZECUSD_otc",
    # commodities
    "UKBrent_otc", "USCrude_otc", "XAGUSD", "XAGUSD_otc", "XAUUSD", "XAUUSD_otc",
    # indices
    "AXJAUD", "CHIA50", "DJIUSD", "F40EUR", "FTSGBP", "HSIHKD", "IBXEUR",
    "JPXJPY", "NDXUSD", "STXEUR",
    # stocks
    "AXP_otc", "BA_otc", "FB_otc", "INTC_otc", "JNJ_otc", "MCD_otc",
    "MSFT_otc", "PFE_otc",
})

_UPPER_ASSETS = {a.upper(): a for a in VALID_ASSETS}

_ALIASES: dict[str, str | None] = {
    # --- crypto (name → Quotex ticker) ---
    "BITCOIN": "BTCUSD_otc", "BTC": "BTCUSD_otc",
    "ETHEREUM": "ETHUSD_otc", "ETH": "ETHUSD_otc",
    "ETHEREUMCLASSIC": "ETCUSD_otc", "ETC": "ETCUSD_otc",
    "LITECOIN": "LTCUSD_otc", "LTC": "LTCUSD_otc",
    "RIPPLE": "XRPUSD_otc", "XRP": "XRPUSD_otc",
    "SOLANA": "SOLUSD_otc", "SOL": "SOLUSD_otc",
    "POLKADOT": "DOTUSD_otc", "DOT": "DOTUSD_otc",
    "TONCOIN": "TONUSD_otc", "TON": "TONUSD_otc",
    "CHAINLINK": "LINUSD_otc", "LINK": "LINUSD_otc",
    "BINANCECOIN": "BNBUSD_otc", "BNB": "BNBUSD_otc",
    "BITCOINCASH": "BCHUSD_otc", "BCH": "BCHUSD_otc",
    "AVALANCHE": "AVAUSD_otc", "AVAX": "AVAUSD_otc",
    "AXIEINFINITY": "AXSUSD_otc", "AXS": "AXSUSD_otc",
    "COSMOS": "ATOUSD_otc", "ATOM": "ATOUSD_otc",
    "DASH": "DASUSD_otc",
    "ZCASH": "ZECUSD_otc", "ZEC": "ZECUSD_otc",
    "TRUEUSD": "TRUUSD_otc", "TRON": "TRUUSD_otc", "TRX": "TRUUSD_otc",
    # --- stocks ---
    "INTEL": "INTC_otc", "MICROSOFT": "MSFT_otc",
    "FACEBOOK": "FB_otc", "META": "FB_otc",
    "BOEING": "BA_otc", "AMERICANEXPRESS": "AXP_otc", "AMEX": "AXP_otc",
    "JOHNSONANDJOHNSON": "JNJ_otc", "JOHNSONJOHNSON": "JNJ_otc",
    "MCDONALDS": "MCD_otc", "PFIZER": "PFE_otc",
    # --- commodities ---
    "GOLD": "XAUUSD", "SILVER": "XAGUSD",
    "BRENT": "UKBrent_otc", "UKBRENT": "UKBrent_otc",
    "CRUDE": "USCrude_otc", "USCRUDE": "USCrude_otc",
    "WTI": "USCrude_otc", "OIL": "USCrude_otc", "PETROLEO": "USCrude_otc",
    # --- indices ---
    "DOWJONES": "DJIUSD", "DOW": "DJIUSD",
    "NASDAQ": "NDXUSD", "NASDAQ100": "NDXUSD",
    "FTSE": "FTSGBP", "FTSE100": "FTSGBP",
    "NIKKEI": "JPXJPY", "NIKKEI225": "JPXJPY",
    "HANGSENG": "HSIHKD",
    "CAC40": "F40EUR", "CAC": "F40EUR",
    "IBEX": "IBXEUR", "IBEX35": "IBXEUR",
    "STOXX": "STXEUR", "STOXX50": "STXEUR", "EUROSTOXX": "STXEUR",
    "CHINAA50": "CHIA50", "CHINA50": "CHIA50",
    "ASX200": "AXJAUD", "ASX": "AXJAUD",
    # --- known non-existent (return None → skip signal) ---
    "APPLE": None, "AAPL": None,
    "TESLA": None, "TSLA": None,
    "AMAZON": None, "AMZN": None,
    "GOOGLE": None, "GOOGL": None, "GOOG": None,
    "NETFLIX": None, "NFLX": None,
    "ALIBABA": None, "BABA": None,
    "DOGECOIN": None, "DOGE": None,
    "CARDANO": None, "ADA": None,
    "FLOKI": None, "SHIBA": None, "SHIB": None,
}

_OTC_RE = re.compile(r"[_\-\s(]?OTC\)?$", re.IGNORECASE)


def normalize_asset(raw: str) -> str | None:
    """Normalize a raw asset string to a valid Quotex ticker.

    Returns the canonical ticker, or ``None`` if the asset is known to be
    unavailable on Quotex (the caller should skip the signal).
    """
    if not raw or not raw.strip():
        return None

    cleaned = raw.strip().upper().replace("/", "").replace(" ", "").replace("-", "")

    is_otc = bool(_OTC_RE.search(cleaned))
    if is_otc:
        cleaned = _OTC_RE.sub("", cleaned)

    # 1) Exact match (case-insensitive against canonical set)
    candidate = f"{cleaned}_otc" if is_otc else cleaned
    canonical = _UPPER_ASSETS.get(candidate.upper())
    if canonical:
        return canonical

    without_otc = _UPPER_ASSETS.get(cleaned.upper())
    if without_otc:
        return without_otc

    # 2) Alias lookup
    alias = _ALIASES.get(cleaned)
    if alias is not None:
        if is_otc and not alias.endswith("_otc"):
            otc_variant = f"{alias}_otc"
            if otc_variant.upper() in _UPPER_ASSETS:
                return _UPPER_ASSETS[otc_variant.upper()]
        return alias
    if cleaned in _ALIASES:  # value is explicitly None
        logger.info("Asset '%s' no disponible en Quotex (lista negra)", raw)
        return None

    # 3) Try appending USD (crypto pattern: {TICKER}USD_otc)
    for suffix in ("USD_otc", "USD"):
        trial = f"{cleaned}{suffix}"
        canonical = _UPPER_ASSETS.get(trial.upper())
        if canonical:
            return canonical

    # 4) Return raw candidate and let _resolve_asset do final validation
    logger.debug("Asset '%s' no mapeado, pasando raw: '%s'", raw, candidate)
    return candidate
