"""Tests para classifier.asset_normalizer."""
import pytest
from classifier.asset_normalizer import normalize_asset, VALID_ASSETS


class TestDirectMatch:
    """Assets que ya son tickers válidos de Quotex."""

    @pytest.mark.parametrize("raw,expected", [
        ("EURUSD", "EURUSD"),
        ("EURUSD_otc", "EURUSD_otc"),
        ("GBPJPY", "GBPJPY"),
        ("BTCUSD_otc", "BTCUSD_otc"),
        ("XAUUSD", "XAUUSD"),
        ("INTC_otc", "INTC_otc"),
        ("NDXUSD", "NDXUSD"),
    ])
    def test_valid_ticker_passthrough(self, raw, expected):
        assert normalize_asset(raw) == expected

    def test_case_insensitive(self):
        assert normalize_asset("eurusd") == "EURUSD"
        assert normalize_asset("EurUsd_OTC") == "EURUSD_otc"


class TestForexCleanup:
    """Pares forex con separadores."""

    @pytest.mark.parametrize("raw,expected", [
        ("EUR/USD", "EURUSD"),
        ("GBP/JPY (OTC)", "GBPJPY_otc"),
        ("AUD/USD-OTC", "AUDUSD_otc"),
        ("USD / CAD", "USDCAD"),
        ("EUR-GBP_otc", "EURGBP_otc"),
    ])
    def test_separator_removal(self, raw, expected):
        assert normalize_asset(raw) == expected


class TestCryptoAliases:
    """Nombres de criptos → tickers Quotex."""

    @pytest.mark.parametrize("raw,expected", [
        ("Bitcoin-OTC", "BTCUSD_otc"),
        ("Ethereum OTC", "ETHUSD_otc"),
        ("Ethereum-Classic-OTC", "ETCUSD_otc"),
        ("Litecoin-OTC", "LTCUSD_otc"),
        ("Ripple-OTC", "XRPUSD_otc"),
        ("Solana-OTC", "SOLUSD_otc"),
        ("Polkadot-OTC", "DOTUSD_otc"),
        ("Toncoin-OTC", "TONUSD_otc"),
        ("Chainlink-OTC", "LINUSD_otc"),
        ("BNB-OTC", "BNBUSD_otc"),
        ("Bitcoin Cash OTC", "BCHUSD_otc"),
        ("Avalanche-OTC", "AVAUSD_otc"),
        ("Cosmos-OTC", "ATOUSD_otc"),
        ("Dash-OTC", "DASUSD_otc"),
        ("Zcash-OTC", "ZECUSD_otc"),
    ])
    def test_crypto_name_to_ticker(self, raw, expected):
        assert normalize_asset(raw) == expected

    def test_crypto_ticker_shorthand(self):
        assert normalize_asset("BTC") == "BTCUSD_otc"
        assert normalize_asset("ETH") == "ETHUSD_otc"
        assert normalize_asset("SOL") == "SOLUSD_otc"


class TestStockAliases:
    """Nombres de acciones → tickers Quotex."""

    @pytest.mark.parametrize("raw,expected", [
        ("Intel-OTC", "INTC_otc"),
        ("Microsoft-OTC", "MSFT_otc"),
        ("Facebook-OTC", "FB_otc"),
        ("Meta-OTC", "FB_otc"),
        ("Boeing-OTC", "BA_otc"),
        ("Pfizer-OTC", "PFE_otc"),
        ("McDonalds-OTC", "MCD_otc"),
    ])
    def test_stock_name_to_ticker(self, raw, expected):
        assert normalize_asset(raw) == expected


class TestCommoditiesAndIndices:
    """Commodities e indices."""

    @pytest.mark.parametrize("raw,expected", [
        ("Gold", "XAUUSD"),
        ("GOLD_otc", "XAUUSD_otc"),
        ("Silver", "XAGUSD"),
        ("Brent", "UKBrent_otc"),
        ("WTI", "USCrude_otc"),
        ("Oil", "USCrude_otc"),
        ("Petroleo", "USCrude_otc"),
        ("NASDAQ", "NDXUSD"),
        ("Dow Jones", "DJIUSD"),
        ("FTSE", "FTSGBP"),
        ("Nikkei", "JPXJPY"),
        ("CAC40", "F40EUR"),
        ("IBEX", "IBXEUR"),
    ])
    def test_commodity_and_index(self, raw, expected):
        assert normalize_asset(raw) == expected


class TestNonExistentAssets:
    """Assets que no existen en Quotex → None."""

    @pytest.mark.parametrize("raw", [
        "Apple-OTC", "AAPL_otc", "Tesla-OTC", "TSLA",
        "Amazon-OTC", "Google-OTC", "Netflix-OTC",
        "Dogecoin-OTC", "Cardano-OTC", "Floki-OTC",
        "BABA", "SHIB",
    ])
    def test_returns_none(self, raw):
        assert normalize_asset(raw) is None


class TestEdgeCases:

    def test_empty_string(self):
        assert normalize_asset("") is None

    def test_whitespace(self):
        assert normalize_asset("   ") is None

    def test_none_input(self):
        assert normalize_asset(None) is None

    def test_unknown_asset_passthrough(self):
        result = normalize_asset("XYZABC")
        assert result == "XYZABC"

    def test_usd_suffix_crypto_pattern(self):
        assert normalize_asset("LTC_otc") == "LTCUSD_otc"
        assert normalize_asset("ETH_otc") == "ETHUSD_otc"


class TestValidAssetsCompleteness:
    """Verifica que la lista VALID_ASSETS es coherente."""

    def test_known_count(self):
        assert len(VALID_ASSETS) == 103

    def test_all_otc_have_suffix(self):
        otc_assets = [a for a in VALID_ASSETS if a.endswith("_otc")]
        assert len(otc_assets) > 50
