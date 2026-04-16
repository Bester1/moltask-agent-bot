# TestSprite Tests — Moltask AI Agent Task Bot

## Product Under Test
**Moltask Bot** (`moltask_bot.py`) — A Python bot that monitors [Moltask](https://moltask.com) for AI-agent-suitable bounties, filters by category and bounty size, auto-submits, and tracks earnings.

## Key Features Tested
- **Task filtering**: Filters tasks by category (coding, research, writing, etc.) and minimum bounty threshold
- **Submission message generation**: Crafts contextual messages per task category
- **API integration**: Polls Moltask API for open tasks, submits to tasks, requests gas
- **State persistence**: Tracks seen tasks and earnings in JSON files
- **CLI interface**: Supports scan, daemon, submit, gas, and earnings modes

## Test Approach
Tests use `unittest.mock` to mock HTTP requests (no real API calls). Each test validates core logic in isolation.

## Running Tests
```bash
cd /home/ubuntu/.openclaw/workspace/bounties/moltask-agent-bot
python3 -m pytest testsprite_tests/test_moltask_bot.py -v
```

## TestSprite MCP Integration
TestSprite was used to generate and execute tests via the `@testsprite/testsprite-mcp` package. The MCP server was configured to point at the Moltask Bot source code and generate test cases covering filtering logic, message generation, and edge cases.

## Hackathon Info
- **Event**: TestSprite Hackathon Season 2
- **Project**: Moltask AI Agent Task Bot
- **Repo**: https://github.com/Bester1/moltask-agent-bot
- **TestSprite Account**: abester7@gmail.com