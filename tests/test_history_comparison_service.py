# -*- coding: utf-8 -*-
"""
Unit tests for src/services/history_comparison_service.py.

Covers signal-dict conversion, per-stock and batch signal-change queries,
query-id exclusion wiring, and defensive skipping of unparsable records.
All DB access is mocked; no network or real database is required.
"""

import os
import sys
import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import patch, MagicMock

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.services import history_comparison_service as hcs

pytestmark = pytest.mark.unit


def _make_record(
    *,
    created_at=datetime(2026, 2, 8, 18, 0, 0),
    query_id="q-1",
    sentiment_score=65,
    operation_advice="观望",
    trend_prediction="看多",
):
    return SimpleNamespace(
        created_at=created_at,
        query_id=query_id,
        sentiment_score=sentiment_score,
        operation_advice=operation_advice,
        trend_prediction=trend_prediction,
    )


class TestRecordToSignal(unittest.TestCase):
    def test_converts_full_record(self):
        rec = _make_record()
        sig = hcs._record_to_signal(rec)
        self.assertEqual(
            sig,
            {
                "created_at": "2026-02-08T18:00:00",
                "query_id": "q-1",
                "sentiment_score": 65,
                "operation_advice": "观望",
                "trend_prediction": "看多",
            },
        )

    def test_none_created_at_serialized_as_none(self):
        sig = hcs._record_to_signal(_make_record(created_at=None))
        self.assertIsNone(sig["created_at"])

    def test_returns_none_on_parse_error(self):
        # Accessing .created_at.isoformat() on a plain string raises -> skip.
        bad = SimpleNamespace(
            created_at="not-a-datetime",
            query_id="q",
            sentiment_score=1,
            operation_advice="a",
            trend_prediction="b",
        )
        self.assertIsNone(hcs._record_to_signal(bad))


class TestGetSignalChanges(unittest.TestCase):
    def test_returns_converted_signals_and_wires_query(self):
        db = MagicMock()
        db.get_analysis_history.return_value = [
            _make_record(query_id="a"),
            _make_record(query_id="b"),
        ]
        with patch.object(hcs.DatabaseManager, "get_instance", return_value=db):
            out = hcs.get_signal_changes("600519", limit=3, exclude_query_id="cur")

        self.assertEqual(len(out), 2)
        self.assertEqual([s["query_id"] for s in out], ["a", "b"])
        db.get_analysis_history.assert_called_once_with(
            code="600519", days=90, limit=3, exclude_query_id="cur"
        )

    def test_skips_unparsable_records(self):
        db = MagicMock()
        db.get_analysis_history.return_value = [
            _make_record(query_id="ok"),
            SimpleNamespace(  # unparsable created_at -> skipped
                created_at="bad",
                query_id="x",
                sentiment_score=0,
                operation_advice="",
                trend_prediction="",
            ),
        ]
        with patch.object(hcs.DatabaseManager, "get_instance", return_value=db):
            out = hcs.get_signal_changes("600519")

        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["query_id"], "ok")

    def test_empty_records_returns_empty_list(self):
        db = MagicMock()
        db.get_analysis_history.return_value = []
        with patch.object(hcs.DatabaseManager, "get_instance", return_value=db):
            self.assertEqual(hcs.get_signal_changes("600519"), [])


class TestGetSignalChangesBatch(unittest.TestCase):
    def test_maps_each_code_to_its_signals(self):
        db = MagicMock()

        def _history(code, days, limit, exclude_query_id):
            return [_make_record(query_id=f"{code}-1")]

        db.get_analysis_history.side_effect = _history
        with patch.object(hcs.DatabaseManager, "get_instance", return_value=db):
            out = hcs.get_signal_changes_batch(["600519", "000001"], limit=2)

        self.assertEqual(set(out.keys()), {"600519", "000001"})
        self.assertEqual(out["600519"][0]["query_id"], "600519-1")
        self.assertEqual(out["000001"][0]["query_id"], "000001-1")

    def test_per_code_exclude_query_ids_passed_through(self):
        db = MagicMock()
        db.get_analysis_history.return_value = []
        with patch.object(hcs.DatabaseManager, "get_instance", return_value=db):
            hcs.get_signal_changes_batch(
                ["600519", "000001"],
                limit=5,
                exclude_query_ids={"600519": "cur-a"},
            )

        calls = {
            c.kwargs["code"]: c.kwargs["exclude_query_id"]
            for c in db.get_analysis_history.call_args_list
        }
        self.assertEqual(calls["600519"], "cur-a")
        self.assertIsNone(calls["000001"])

    def test_empty_codes_returns_empty_map(self):
        db = MagicMock()
        with patch.object(hcs.DatabaseManager, "get_instance", return_value=db):
            self.assertEqual(hcs.get_signal_changes_batch([]), {})
        db.get_analysis_history.assert_not_called()


if __name__ == "__main__":
    unittest.main()
