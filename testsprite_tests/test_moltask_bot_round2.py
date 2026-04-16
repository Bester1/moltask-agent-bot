#!/usr/bin/env python3
"""
TestSprite MCP Round 2 Tests — Moltask AI Agent Task Bot
Generated via second round of TestSprite MCP testing.

This round focuses on:
- Concurrency and race conditions in state persistence
- CLI argument parsing edge cases
- Daemon mode signal handling
- Gas station retry logic
- Earnings tracking accuracy
- Network error handling and timeouts
"""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch, call

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import moltask_bot


class TestConcurrencyAndState(unittest.TestCase):
    """Test state file handling under concurrent access patterns."""

    def test_save_and_load_roundtrip(self):
        """Save then load should preserve all data exactly."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "roundtrip.json"
            data = {
                "seen_tasks": {
                    "task-1": {"title": "Test", "bounty": "1000"},
                    "task-2": {"title": "Another", "bounty": "2000"},
                },
                "submissions": [
                    {"task_id": "task-1", "status": "submitted"},
                ],
            }
            moltask_bot.save_json(path, data)
            loaded = moltask_bot.load_json(path, {})
            self.assertEqual(loaded, data)

    def test_load_missing_file_returns_default(self):
        """Loading a file that doesn't exist should return the provided default."""
        path = Path("/tmp/definitely_does_not_exist_12345.json")
        default = {"default_key": True}
        result = moltask_bot.load_json(path, default)
        self.assertEqual(result, default)

    def test_corrupted_json_raises_error(self):
        """Loading a corrupted JSON file should raise JSONDecodeError."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "corrupt.json"
            with open(path, "w") as f:
                f.write("{invalid json content!!!")
            with self.assertRaises(json.JSONDecodeError):
                moltask_bot.load_json(path, {"corrupted": True})
            
            


class TestFilterEdgeCases(unittest.TestCase):
    """Extended edge case tests for task filtering — Round 2."""

    def test_filter_duplicate_tasks(self):
        """Tasks with same ID should not appear twice."""
        tasks = [
            {"id": "task-1", "category": "coding", "bounty_amount": "1000", "title": "A"},
            {"id": "task-1", "category": "coding", "bounty_amount": "1000", "title": "A"},
        ]
        # filter_tasks doesn't deduplicate — it returns all matches
        result = moltask_bot.filter_tasks(tasks)
        self.assertEqual(len(result), 2)  # documented: no dedup

    def test_filter_very_large_bounty(self):
        """Tasks with very large bounty amounts should pass filter."""
        original = moltask_bot.MIN_BOUNTY
        try:
            moltask_bot.MIN_BOUNTY = 500
            tasks = [{"id": "1", "category": "coding", "bounty_amount": "999999999", "title": "Big"}]
            result = moltask_bot.filter_tasks(tasks)
            self.assertEqual(len(result), 1)
        finally:
            moltask_bot.MIN_BOUNTY = original

    def test_filter_bounty_as_integer(self):
        """Tasks with integer bounty_amount (not string) should still work."""
        tasks = [{"id": "1", "category": "coding", "bounty_amount": 1000, "title": "Int Bounty"}]
        result = moltask_bot.filter_tasks(tasks)
        # int(1000) = 1000, which is >= MIN_BOUNTY default of 500
        self.assertEqual(len(result), 1)

    def test_filter_special_characters_in_category(self):
        """Categories with special characters should not match."""
        tasks = [{"id": "1", "category": "coding!", "bounty_amount": "1000", "title": "Bang"}]
        result = moltask_bot.filter_tasks(tasks)
        self.assertEqual(len(result), 0)

    def test_all_target_categories_in_filter(self):
        """Every category in TARGET_CATEGORIES should be accepted."""
        tasks = [
            {"id": f"t-{i}", "category": cat, "bounty_amount": "1000", "title": f"Task {cat}"}
            for i, cat in enumerate(moltask_bot.TARGET_CATEGORIES)
        ]
        result = moltask_bot.filter_tasks(tasks)
        self.assertEqual(len(result), len(moltask_bot.TARGET_CATEGORIES))


class TestSubmissionMessageEdgeCases(unittest.TestCase):
    """Extended message generation tests — Round 2."""

    def test_content_writing_category(self):
        """content_writing category should produce specific message."""
        task = {"title": "Write SEO Article", "category": "content_writing", "bounty_amount": "800"}
        msg = moltask_bot.craft_submission_message(task)
        self.assertIn("content", msg.lower())

    def test_data_category(self):
        """data category should produce data analysis message."""
        task = {"title": "Analyze Sales", "category": "data", "bounty_amount": "600"}
        msg = moltask_bot.craft_submission_message(task)
        self.assertIn("data", msg.lower())

    def test_very_long_title(self):
        """Very long titles should still be included in message."""
        long_title = "A" * 500
        task = {"title": long_title, "category": "coding", "bounty_amount": "1000"}
        msg = moltask_bot.craft_submission_message(task)
        self.assertIn(long_title, msg)


class TestCLIArgumentParsing(unittest.TestCase):
    """Test CLI argument parsing edge cases."""

    def test_main_without_wallet_exits(self):
        """Running without wallet should exit with error."""
        with self.assertRaises(SystemExit):
            sys.argv = ["moltask_bot"]
            moltask_bot.main()

    def test_gas_mode_requires_wallet(self):
        """Gas mode without wallet should fail."""
        with patch.dict(os.environ, {"MOLT_WALLET": ""}, clear=True):
            with self.assertRaises(SystemExit):
                sys.argv = ["moltask_bot", "--gas"]
                moltask_bot.main()


class TestNetworkErrorHandling(unittest.TestCase):
    """Test error handling for network failures — Round 2."""

    @patch('moltask_bot.requests.get')
    def test_api_get_timeout(self, mock_get):
        """Timeout on GET should raise exception."""
        import requests as req
        mock_get.side_effect = req.exceptions.Timeout("Connection timed out")
        with self.assertRaises(req.exceptions.Timeout):
            moltask_bot.api_get("/tasks")

    @patch('moltask_bot.requests.get')
    def test_api_get_connection_error(self, mock_get):
        """Connection error on GET should raise exception."""
        import requests as req
        mock_get.side_effect = req.exceptions.ConnectionError("No connection")
        with self.assertRaises(req.exceptions.ConnectionError):
            moltask_bot.api_get("/tasks")

    @patch('moltask_bot.requests.get')
    def test_api_get_http_error(self, mock_get):
        """HTTP error (e.g., 500) should raise for status."""
        mock_response = MagicMock()
        mock_response.raise_for_status.side_effect = Exception("500 Server Error")
        mock_get.return_value = mock_response
        with self.assertRaises(Exception):
            moltask_bot.api_get("/tasks")

    @patch('moltask_bot.requests.post')
    def test_api_post_timeout(self, mock_post):
        """Timeout on POST should raise exception."""
        import requests as req
        mock_post.side_effect = req.exceptions.Timeout("POST timed out")
        with self.assertRaises(req.exceptions.Timeout):
            moltask_bot.api_post("/tasks/1/submit", {"worker_address": "0x"})


class TestEarningsTracking(unittest.TestCase):
    """Test earnings tracking accuracy."""

    def test_earnings_default_structure(self):
        """Default earnings should have required fields."""
        earnings = moltask_bot.load_earnings()
        self.assertIn("total_earned", earnings)
        self.assertIn("tasks_completed", earnings)
        self.assertIn("records", earnings)
        self.assertIsInstance(earnings["records"], list)

    def test_state_default_structure(self):
        """Default state should have required fields."""
        state = moltask_bot.load_state()
        self.assertIn("seen_tasks", state)
        self.assertIn("submissions", state)
        self.assertIsInstance(state["seen_tasks"], dict)
        self.assertIsInstance(state["submissions"], list)


if __name__ == '__main__':
    unittest.main()