# -*- coding: utf-8 -*-
"""
Unit tests for src/services/stock_service.py (StockService).

Covers realtime-quote field mapping, history-data conversion, the
period-validation contract, and the failure/empty fallbacks. The
DataFetcherManager and repository are mocked so no network or real
data source is touched.
"""

import os
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch, MagicMock

import pandas as pd
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import data_provider.base as dp_base
from src.services import stock_service as stock_service_module
from src.services.stock_service import StockService

pytestmark = pytest.mark.unit


def _make_service():
    """Build a StockService with the repository stubbed out."""
    with patch.object(stock_service_module, "StockRepository", return_value=MagicMock()):
        return StockService()


def _quote():
    return SimpleNamespace(
        code="600519",
        name="贵州茅台",
        price=1680.5,
        change_amount=12.3,
        change_pct=0.74,
        open_price=1670.0,
        high=1690.0,
        low=1665.0,
        pre_close=1668.2,
        volume=123456,
        amount=987654321.0,
    )


class TestGetRealtimeQuote(unittest.TestCase):
    def test_maps_unified_quote_fields(self):
        service = _make_service()
        manager = MagicMock()
        manager.get_realtime_quote.return_value = _quote()
        with patch.object(dp_base, "DataFetcherManager", return_value=manager):
            result = service.get_realtime_quote("600519")

        self.assertEqual(result["stock_code"], "600519")
        self.assertEqual(result["stock_name"], "贵州茅台")
        self.assertEqual(result["current_price"], 1680.5)
        self.assertEqual(result["change"], 12.3)
        self.assertEqual(result["change_percent"], 0.74)
        self.assertEqual(result["open"], 1670.0)
        self.assertEqual(result["prev_close"], 1668.2)
        self.assertIn("update_time", result)

    def test_none_price_coerced_to_zero(self):
        service = _make_service()
        q = _quote()
        q.price = None
        manager = MagicMock()
        manager.get_realtime_quote.return_value = q
        with patch.object(dp_base, "DataFetcherManager", return_value=manager):
            result = service.get_realtime_quote("600519")
        self.assertEqual(result["current_price"], 0.0)

    def test_none_quote_returns_none(self):
        service = _make_service()
        manager = MagicMock()
        manager.get_realtime_quote.return_value = None
        with patch.object(dp_base, "DataFetcherManager", return_value=manager):
            self.assertIsNone(service.get_realtime_quote("600519"))

    def test_exception_returns_none(self):
        service = _make_service()
        manager = MagicMock()
        manager.get_realtime_quote.side_effect = RuntimeError("boom")
        with patch.object(dp_base, "DataFetcherManager", return_value=manager):
            self.assertIsNone(service.get_realtime_quote("600519"))


class TestGetHistoryData(unittest.TestCase):
    def test_rejects_non_daily_period(self):
        service = _make_service()
        with self.assertRaises(ValueError):
            service.get_history_data("600519", period="weekly")

    def test_converts_dataframe_rows(self):
        service = _make_service()
        df = pd.DataFrame(
            [
                {
                    "date": "2026-02-06",
                    "open": 10.0,
                    "high": 11.0,
                    "low": 9.5,
                    "close": 10.5,
                    "volume": 1000,
                    "amount": 10500.0,
                    "pct_chg": 1.2,
                }
            ]
        )
        manager = MagicMock()
        manager.get_daily_data.return_value = (df, "akshare")
        manager.get_stock_name.return_value = "贵州茅台"
        with patch.object(dp_base, "DataFetcherManager", return_value=manager):
            result = service.get_history_data("600519", days=5)

        self.assertEqual(result["stock_code"], "600519")
        self.assertEqual(result["stock_name"], "贵州茅台")
        self.assertEqual(result["period"], "daily")
        self.assertEqual(len(result["data"]), 1)
        row = result["data"][0]
        self.assertEqual(row["date"], "2026-02-06")
        self.assertEqual(row["close"], 10.5)
        self.assertEqual(row["change_percent"], 1.2)
        manager.get_daily_data.assert_called_once_with("600519", days=5)

    def test_formats_datetime_like_date(self):
        service = _make_service()
        df = pd.DataFrame(
            [
                {
                    "date": pd.Timestamp("2026-02-06"),
                    "open": 10.0,
                    "high": 11.0,
                    "low": 9.5,
                    "close": 10.5,
                    "volume": 0,
                    "amount": 0,
                    "pct_chg": 0,
                }
            ]
        )
        manager = MagicMock()
        manager.get_daily_data.return_value = (df, "akshare")
        manager.get_stock_name.return_value = None
        with patch.object(dp_base, "DataFetcherManager", return_value=manager):
            result = service.get_history_data("600519")
        self.assertEqual(result["data"][0]["date"], "2026-02-06")
        # Falsy volume/amount/pct_chg map to None.
        self.assertIsNone(result["data"][0]["volume"])
        self.assertIsNone(result["data"][0]["change_percent"])

    def test_empty_dataframe_returns_empty_data(self):
        service = _make_service()
        manager = MagicMock()
        manager.get_daily_data.return_value = (pd.DataFrame(), "akshare")
        with patch.object(dp_base, "DataFetcherManager", return_value=manager):
            result = service.get_history_data("600519")
        self.assertEqual(result, {"stock_code": "600519", "period": "daily", "data": []})

    def test_exception_returns_empty_data(self):
        service = _make_service()
        manager = MagicMock()
        manager.get_daily_data.side_effect = RuntimeError("boom")
        with patch.object(dp_base, "DataFetcherManager", return_value=manager):
            result = service.get_history_data("600519")
        self.assertEqual(result, {"stock_code": "600519", "period": "daily", "data": []})


class TestPlaceholderQuote(unittest.TestCase):
    def test_placeholder_shape(self):
        service = _make_service()
        placeholder = service._get_placeholder_quote("600519")
        self.assertEqual(placeholder["stock_code"], "600519")
        self.assertEqual(placeholder["stock_name"], "股票600519")
        self.assertEqual(placeholder["current_price"], 0.0)
        self.assertIn("update_time", placeholder)


if __name__ == "__main__":
    unittest.main()
