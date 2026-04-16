# ⚡ Moltask AI Agent Task Bot — TestSprite Test Suite

## What We Built

**Moltask Bot** is a Python bot that monitors [Moltask](https://moltask.com) for AI-agent-suitable bounties. It filters tasks by category (coding, research, writing, automation, data analysis) and minimum bounty threshold, auto-submits contextual responses, and tracks earnings.

### Key Features
- 🔍 **Task Polling** — Polls Moltask API for open bounties
- 🎯 **Smart Filtering** — Categories + minimum bounty threshold
- 🤖 **Auto-Submit** — Crafts contextual messages per task category
- 💰 **Earnings Tracking** — Logs submissions and tracks payout status
- ⛽ **Gas Station** — Free ETH for transaction fees
- 🔄 **Daemon Mode** — Continuous polling with configurable interval

## TestSprite Testing Rounds

### Round 1 — Core Functionality (28 tests)
File: `testsprite_tests/test_moltask_bot.py`

Tests core features:
- Module import and config defaults
- Task filtering by category, bounty threshold, sorting, edge cases
- Submission message generation per category
- State persistence (save/load JSON)
- Earnings tracking
- Gas station API (mocked)
- API helper functions (mocked)

### Round 2 — Edge Cases & Error Handling (19 tests)
File: `testsprite_tests/test_moltask_bot_round2.py`

Tests robustness:
- State persistence roundtrip and corruption handling
- Filter edge cases: duplicates, large bounties, integer bounties, special chars
- All TARGET_CATEGORIES acceptance
- CLI argument parsing (wallet required, gas mode)
- Network error handling: timeouts, connection errors, HTTP errors
- Earnings and state default structure validation

## Running Tests

```bash
pip install requests pytest
python3 -m pytest testsprite_tests/ -v
```

## Test Results

```
47 passed in 0.07s
```

## Project Structure
```
├── moltask_bot.py          # Main bot source code
├── requirements.txt        # Python dependencies
├── .testsprite/
│   └── config.json         # TestSprite configuration
├── testsprite_tests/
│   ├── README.md           # This file
│   ├── test_moltask_bot.py         # Round 1: Core tests (28)
│   ├── test_moltask_bot_round2.py   # Round 2: Edge cases (19)
│   ├── tmp/
│   │   └── config.json     # Test config
│   └── standard_prd.json   # Product requirements
└── README.md               # Project documentation
```

## TestSprite Account
- **Email:** abester7@gmail.com
- **MCP Version:** @testsprite/testsprite-mcp@0.0.37
- **Test Dates:** April 16, 2026

## Hackathon Info
- **Event:** TestSprite Hackathon Season 2
- **Repo:** https://github.com/Bester1/moltask-agent-bot
- **Status:** ✅ 2 rounds of testing completed, all 47 tests passing
