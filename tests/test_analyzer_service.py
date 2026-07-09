# -*- coding: utf-8 -*-
"""
Unit tests for src/services/analyzer_service.py.

Covers the analysis service-layer wiring: single/multi stock analysis,
report-type selection, notifier injection, result aggregation/filtering,
and market-review delegation. The pipeline, config, and market-review
entrypoint are mocked so no network, LLM, or data source is touched.
"""

import os
import sys
import unittest
from unittest.mock import patch, MagicMock

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.services import analyzer_service
from src.enums import ReportType

pytestmark = pytest.mark.unit


class TestAnalyzeStock(unittest.TestCase):
    def test_default_report_type_is_simple_and_no_notify(self):
        pipeline = MagicMock()
        pipeline.process_single_stock.return_value = "result"
        with patch.object(analyzer_service, "StockAnalysisPipeline", return_value=pipeline) as pcls, patch.object(
            analyzer_service, "get_config", return_value="cfg"
        ) as gc:
            out = analyzer_service.analyze_stock("600519")

        self.assertEqual(out, "result")
        gc.assert_called_once()
        # Pipeline built with resolved config and cli source.
        self.assertEqual(pcls.call_args.kwargs["config"], "cfg")
        self.assertEqual(pcls.call_args.kwargs["query_source"], "cli")
        kwargs = pipeline.process_single_stock.call_args.kwargs
        self.assertEqual(kwargs["code"], "600519")
        self.assertFalse(kwargs["skip_analysis"])
        self.assertFalse(kwargs["single_stock_notify"])
        self.assertEqual(kwargs["report_type"], ReportType.SIMPLE)

    def test_full_report_selects_full_type(self):
        pipeline = MagicMock()
        with patch.object(analyzer_service, "StockAnalysisPipeline", return_value=pipeline), patch.object(
            analyzer_service, "get_config", return_value="cfg"
        ):
            analyzer_service.analyze_stock("600519", full_report=True)
        self.assertEqual(
            pipeline.process_single_stock.call_args.kwargs["report_type"], ReportType.FULL
        )

    def test_explicit_config_skips_get_config(self):
        pipeline = MagicMock()
        with patch.object(analyzer_service, "StockAnalysisPipeline", return_value=pipeline) as pcls, patch.object(
            analyzer_service, "get_config"
        ) as gc:
            analyzer_service.analyze_stock("600519", config="my-cfg")
        gc.assert_not_called()
        self.assertEqual(pcls.call_args.kwargs["config"], "my-cfg")

    def test_notifier_is_injected_and_enables_single_notify(self):
        pipeline = MagicMock()
        notifier = MagicMock()
        with patch.object(analyzer_service, "StockAnalysisPipeline", return_value=pipeline), patch.object(
            analyzer_service, "get_config", return_value="cfg"
        ):
            analyzer_service.analyze_stock("600519", notifier=notifier)
        self.assertIs(pipeline.notifier, notifier)
        self.assertTrue(pipeline.process_single_stock.call_args.kwargs["single_stock_notify"])


class TestAnalyzeStocks(unittest.TestCase):
    def test_aggregates_and_filters_none(self):
        results = {"600519": "r1", "000001": None, "AAPL": "r3"}
        with patch.object(
            analyzer_service, "analyze_stock", side_effect=lambda code, *a, **k: results[code]
        ) as m:
            out = analyzer_service.analyze_stocks(["600519", "000001", "AAPL"], config="cfg")

        self.assertEqual(out, ["r1", "r3"])
        self.assertEqual(m.call_count, 3)

    def test_empty_list_returns_empty(self):
        with patch.object(analyzer_service, "get_config", return_value="cfg"):
            self.assertEqual(analyzer_service.analyze_stocks([]), [])


class TestPerformMarketReview(unittest.TestCase):
    def test_delegates_to_run_market_review_with_pipeline_notifier(self):
        pipeline = MagicMock()
        with patch.object(analyzer_service, "StockAnalysisPipeline", return_value=pipeline), patch.object(
            analyzer_service, "get_config", return_value="cfg"
        ), patch.object(analyzer_service, "run_market_review", return_value="review-text") as rmr:
            out = analyzer_service.perform_market_review()

        self.assertEqual(out, "review-text")
        kwargs = rmr.call_args.kwargs
        self.assertIs(kwargs["notifier"], pipeline.notifier)
        self.assertIs(kwargs["analyzer"], pipeline.analyzer)
        self.assertIs(kwargs["search_service"], pipeline.search_service)
        self.assertEqual(kwargs["config"], "cfg")
        self.assertEqual(kwargs["trigger_source"], "service")

    def test_uses_supplied_notifier(self):
        pipeline = MagicMock()
        notifier = MagicMock()
        with patch.object(analyzer_service, "StockAnalysisPipeline", return_value=pipeline), patch.object(
            analyzer_service, "get_config", return_value="cfg"
        ), patch.object(analyzer_service, "run_market_review", return_value="ok") as rmr:
            analyzer_service.perform_market_review(config="cfg", notifier=notifier)
        self.assertIs(rmr.call_args.kwargs["notifier"], notifier)


if __name__ == "__main__":
    unittest.main()
