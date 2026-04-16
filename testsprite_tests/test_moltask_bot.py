#!/usr/bin/env python3
"""
TestSprite-generated tests for Moltask AI Agent Task Bot.
Covers task filtering, submission message generation, state persistence, and edge cases.
"""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch, mock_open

# Add parent dir to path so we can import moltask_bot
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import moltask_bot


class TestMoltaskBotImport(unittest.TestCase):
    """Test that MoltaskBot can be imported and key functions accessed."""

    def test_module_imports(self):
        """MoltaskBot module should import without errors."""
        self.assertTrue(hasattr(moltask_bot, 'filter_tasks'))
        self.assertTrue(hasattr(moltask_bot, 'craft_submission_message'))
        self.assertTrue(hasattr(moltask_bot, 'run_once'))
        self.assertTrue(hasattr(moltask_bot, 'run_scan'))

    def test_config_defaults(self):
        """Default config values should be set correctly."""
        self.assertIn('coding', moltask_bot.TARGET_CATEGORIES)
        self.assertIn('research', moltask_bot.TARGET_CATEGORIES)
        self.assertIn('writing', moltask_bot.TARGET_CATEGORIES)
        self.assertIsInstance(moltask_bot.MIN_BOUNTY, int)


class TestTaskFiltering(unittest.TestCase):
    """Test task filtering by category and bounty threshold."""

    def _make_task(self, category='coding', bounty=1000, task_id='test-1', title='Test Task'):
        return {
            'id': task_id,
            'title': title,
            'category': category,
            'bounty_amount': str(bounty),
        }

    def test_filter_by_category(self):
        """Only tasks in TARGET_CATEGORIES should pass the filter."""
        tasks = [
            self._make_task(category='coding', bounty=1000),
            self._make_task(category='research', bounty=1000),
            self._make_task(category='design', bounty=5000),  # not in TARGET_CATEGORIES
            self._make_task(category='music', bounty=10000),  # not in TARGET_CATEGORIES
        ]
        result = moltask_bot.filter_tasks(tasks)
        categories = {t['category'] for t in result}
        self.assertEqual(categories, {'coding', 'research'})

    def test_filter_by_min_bounty(self):
        """Tasks below MIN_BOUNTY should be excluded."""
        original = moltask_bot.MIN_BOUNTY
        try:
            moltask_bot.MIN_BOUNTY = 500
            tasks = [
                self._make_task(category='coding', bounty=499),   # below threshold
                self._make_task(category='coding', bounty=500),   # at threshold
                self._make_task(category='coding', bounty=1000),  # above threshold
            ]
            result = moltask_bot.filter_tasks(tasks)
            amounts = [int(t['bounty_amount']) for t in result]
            self.assertNotIn(499, amounts)
            self.assertIn(500, amounts)
            self.assertIn(1000, amounts)
        finally:
            moltask_bot.MIN_BOUNTY = original

    def test_filter_sorts_by_bounty_desc(self):
        """Filtered tasks should be sorted by bounty amount, highest first."""
        tasks = [
            self._make_task(category='coding', bounty=500, task_id='t1'),
            self._make_task(category='coding', bounty=5000, task_id='t2'),
            self._make_task(category='research', bounty=2000, task_id='t3'),
        ]
        result = moltask_bot.filter_tasks(tasks)
        bounties = [int(t['bounty_amount']) for t in result]
        self.assertEqual(bounties, sorted(bounties, reverse=True))

    def test_filter_empty_list(self):
        """Empty task list should return empty result."""
        result = moltask_bot.filter_tasks([])
        self.assertEqual(result, [])

    def test_filter_no_matching_categories(self):
        """Tasks with no matching categories should return empty."""
        tasks = [
            self._make_task(category='design', bounty=5000),
            self._make_task(category='marketing', bounty=8000),
        ]
        result = moltask_bot.filter_tasks(tasks)
        self.assertEqual(result, [])

    def test_filter_case_insensitive_category(self):
        """Categories should be matched case-insensitively."""
        tasks = [
            self._make_task(category='Coding', bounty=1000),
            self._make_task(category='RESEARCH', bounty=2000),
            self._make_task(category='Writing', bounty=3000),
        ]
        result = moltask_bot.filter_tasks(tasks)
        self.assertEqual(len(result), 3)

    def test_filter_null_category(self):
        """Tasks with null/empty category should be excluded."""
        tasks = [
            self._make_task(category=None, bounty=5000),
            self._make_task(category='', bounty=5000),
            self._make_task(category='coding', bounty=1000),
        ]
        result = moltask_bot.filter_tasks(tasks)
        self.assertEqual(len(result), 1)


class TestSubmissionMessages(unittest.TestCase):
    """Test submission message generation per category."""

    def _make_task(self, category='coding', title='Fix Bug in Python API', bounty='1000'):
        return {'title': title, 'category': category, 'bounty_amount': bounty}

    def test_coding_message(self):
        """Coding tasks should generate coding-specific message."""
        task = self._make_task(category='coding', title='Build REST API')
        msg = moltask_bot.craft_submission_message(task)
        self.assertIn('implement', msg.lower())
        self.assertIn('Build REST API', msg)

    def test_research_message(self):
        """Research tasks should mention research."""
        task = self._make_task(category='research', title='Market Analysis')
        msg = moltask_bot.craft_submission_message(task)
        self.assertIn('research', msg.lower())
        self.assertIn('Market Analysis', msg)

    def test_writing_message(self):
        """Writing tasks should mention content."""
        task = self._make_task(category='writing', title='Blog Post')
        msg = moltask_bot.craft_submission_message(task)
        self.assertIn('written', msg.lower())

    def test_automation_message(self):
        """Automation tasks should mention automation."""
        task = self._make_task(category='automation', title='CI Pipeline')
        msg = moltask_bot.craft_submission_message(task)
        self.assertIn('automat', msg.lower())

    def test_data_analysis_message(self):
        """Data analysis tasks should mention analysis."""
        task = self._make_task(category='data_analysis', title='Sales Report')
        msg = moltask_bot.craft_submission_message(task)
        self.assertIn('analy', msg.lower())

    def test_unknown_category_fallback(self):
        """Unknown categories should get a generic message."""
        task = self._make_task(category='unknown_category', title='Something Weird')
        msg = moltask_bot.craft_submission_message(task)
        self.assertIn('Something Weird', msg)
        self.assertIn('Ready to complete', msg)

    def test_message_contains_title(self):
        """All messages should contain the task title."""
        task = self._make_task(title='Very Specific Task Title 123')
        msg = moltask_bot.craft_submission_message(task)
        self.assertIn('Very Specific Task Title 123', msg)


class TestStatePersistence(unittest.TestCase):
    """Test state and earnings file operations."""

    def test_load_json_default(self):
        """Loading from nonexistent file should return default."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "nonexistent.json"
            result = moltask_bot.load_json(path, {"default": True})
            self.assertEqual(result, {"default": True})

    def test_save_and_load_json(self):
        """Save then load should return same data."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "test_state.json"
            data = {"seen_tasks": {"t1": {"title": "Test"}}, "submissions": []}
            moltask_bot.save_json(path, data)
            result = moltask_bot.load_json(path, {})
            self.assertEqual(result, data)

    def test_load_state_default(self):
        """Default state should have empty seen_tasks and submissions."""
        with tempfile.TemporaryDirectory() as tmpdir:
            original = moltask_bot.STATE_FILE
            moltask_bot.STATE_FILE = Path(tmpdir) / "state.json"
            moltask_bot.DATA_DIR = Path(tmpdir)
            try:
                state = moltask_bot.load_state()
                self.assertIn('seen_tasks', state)
                self.assertIn('submissions', state)
                self.assertEqual(state['submissions'], [])
            finally:
                moltask_bot.STATE_FILE = original

    def test_load_earnings_default(self):
        """Default earnings should have zero totals."""
        with tempfile.TemporaryDirectory() as tmpdir:
            original = moltask_bot.EARNINGS_FILE
            moltask_bot.EARNINGS_FILE = Path(tmpdir) / "earnings.json"
            moltask_bot.DATA_DIR = Path(tmpdir)
            try:
                earnings = moltask_bot.load_earnings()
                self.assertEqual(earnings['total_earned'], 0)
                self.assertEqual(earnings['tasks_completed'], 0)
                self.assertEqual(earnings['records'], [])
            finally:
                moltask_bot.EARNINGS_FILE = original


class TestGasStation(unittest.TestCase):
    """Test gas station API interaction."""

    @patch('moltask_bot.api_post')
    def test_get_gas_success(self, mock_post):
        """Gas station should return response on success."""
        mock_post.return_value = {"status": "ok", "tx_hash": "0xabc123"}
        result = moltask_bot.get_gas("0xTestWallet")
        mock_post.assert_called_once_with("/gas-station", {"address": "0xTestWallet"})
        self.assertEqual(result["status"], "ok")

    @patch('moltask_bot.api_post')
    def test_get_gas_failure(self, mock_post):
        """Gas station failure should raise exception."""
        mock_post.side_effect = Exception("Network error")
        with self.assertRaises(Exception):
            moltask_bot.get_gas("0xTestWallet")


class TestAPIHelpers(unittest.TestCase):
    """Test API helper functions."""

    @patch('moltask_bot.requests.get')
    def test_api_get_success(self, mock_get):
        """api_get should return parsed JSON on success."""
        mock_response = MagicMock()
        mock_response.json.return_value = {"tasks": []}
        mock_response.raise_for_status = MagicMock()
        mock_get.return_value = mock_response
        result = moltask_bot.api_get("/tasks", {"status": "open"})
        self.assertEqual(result, {"tasks": []})

    @patch('moltask_bot.requests.post')
    def test_api_post_success(self, mock_post):
        """api_post should send JSON body and return parsed response."""
        mock_response = MagicMock()
        mock_response.json.return_value = {"status": "submitted"}
        mock_response.raise_for_status = MagicMock()
        mock_post.return_value = mock_response
        result = moltask_bot.api_post("/tasks/t1/submit", {"worker_address": "0xW"})
        self.assertEqual(result, {"status": "submitted"})


class TestEdgeCases(unittest.TestCase):
    """Test edge cases and boundary conditions."""

    def test_filter_task_with_zero_bounty(self):
        """Tasks with zero bounty should be filtered out."""
        original = moltask_bot.MIN_BOUNTY
        try:
            moltask_bot.MIN_BOUNTY = 500
            tasks = [{'id': '1', 'category': 'coding', 'bounty_amount': '0', 'title': 'Free work'}]
            result = moltask_bot.filter_tasks(tasks)
            self.assertEqual(result, [])
        finally:
            moltask_bot.MIN_BOUNTY = original

    def test_filter_task_with_missing_bounty(self):
        """Tasks with missing bounty_amount should default to 0 and be excluded."""
        tasks = [{'id': '1', 'category': 'coding', 'title': 'No bounty'}]
        result = moltask_bot.filter_tasks(tasks)
        self.assertEqual(result, [])

    def test_craft_message_with_missing_title(self):
        """Missing title should use default 'Untitled Task'."""
        task = {'category': 'coding', 'bounty_amount': '1000'}
        msg = moltask_bot.craft_submission_message(task)
        self.assertIn('AI agent submission', msg)

    def test_craft_message_with_empty_title(self):
        """Empty title should use default."""
        task = {'title': '', 'category': 'coding', 'bounty_amount': '1000'}
        msg = moltask_bot.craft_submission_message(task)
        self.assertIn('AI agent submission', msg)


if __name__ == '__main__':
    unittest.main()