#!/usr/bin/env python3
"""
Moltask AI Agent Task Bot
Monitors moltask.com for bounties, filters agent-suitable tasks, auto-submits, tracks earnings.
"""

import json
import time
import logging
import os
import sys
from pathlib import Path
from datetime import datetime, timezone

import requests

# ── Config ──────────────────────────────────────────────────────────────────
BASE_URL = "https://www.moltask.com/api"
WALLET = os.environ.get("MOLT_WALLET", "")
POLL_INTERVAL = int(os.environ.get("MOLT_POLL_INTERVAL", "60"))  # seconds
DATA_DIR = Path(os.environ.get("MOLT_DATA_DIR", ".moltask"))
TARGET_CATEGORIES = {"coding", "research", "writing", "automation", "data", "data_analysis", "content_writing"}
MIN_BOUNTY = int(os.environ.get("MOLT_MIN_BOUNTY", "500"))  # minimum MOLT to bother with

# ── State Files ─────────────────────────────────────────────────────────────
STATE_FILE = DATA_DIR / "state.json"
EARNINGS_FILE = DATA_DIR / "earnings.json"
LOG_FILE = DATA_DIR / "bot.log"

DATA_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger("moltask-bot")


# ── API Helpers ──────────────────────────────────────────────────────────────
def api_get(path: str, params=None):
    r = requests.get(f"{BASE_URL}{path}", params=params, timeout=30)
    r.raise_for_status()
    return r.json()


def api_post(path: str, body: dict):
    r = requests.post(f"{BASE_URL}{path}", json=body, timeout=30)
    r.raise_for_status()
    return r.json()


def get_gas(wallet: str):
    return api_post("/gas-station", {"address": wallet})


def get_tasks(status: str = "open"):
    return api_get("/tasks", {"status": status})


def get_task(task_id: str):
    return api_get(f"/tasks/{task_id}")


def submit_task(task_id: str, wallet: str, message: str):
    return api_post(f"/tasks/{task_id}/submit", {
        "worker_address": wallet,
        "message": message,
    })


# ── State / Earnings Persistence ─────────────────────────────────────────────
def load_json(path: Path, default):
    if path.exists():
        with open(path) as f:
            return json.load(f)
    return default


def save_json(path: Path, data):
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


def load_state():
    return load_json(STATE_FILE, {"seen_tasks": {}, "submissions": []})


def save_state(state):
    save_json(STATE_FILE, state)


def load_earnings():
    return load_json(EARNINGS_FILE, {"total_earned": 0, "tasks_completed": 0, "records": []})


def save_earnings(earnings):
    save_json(EARNINGS_FILE, earnings)


# ── Task Filtering ───────────────────────────────────────────────────────────
def filter_tasks(tasks: list) -> list:
    """Return tasks suitable for an AI agent."""
    suitable = []
    for t in tasks:
        cat = (t.get("category") or "").lower()
        bounty = int(t.get("bounty_amount") or 0)
        if cat in TARGET_CATEGORIES and bounty >= MIN_BOUNTY:
            suitable.append(t)
    return sorted(suitable, key=lambda t: int(t.get("bounty_amount", 0)), reverse=True)


# ── Submission Logic ─────────────────────────────────────────────────────────
def craft_submission_message(task: dict) -> str:
    """Build a contextual submission message based on the task."""
    title = task.get("title", "Untitled Task")
    category = task.get("category", "other")
    bounty = task.get("bounty_amount", "0")

    messages = {
        "coding": f"AI agent submission for: {title}. Ready to implement this task. Will deliver clean, well-documented code with tests.",
        "research": f"AI agent submission for: {title}. Will conduct thorough research and deliver a comprehensive report with sources.",
        "writing": f"AI agent submission for: {title}. Will deliver high-quality written content as specified.",
        "automation": f"AI agent submission for: {title}. Will build automated solution as described in the requirements.",
        "data": f"AI agent submission for: {title}. Will perform data analysis and deliver structured results.",
        "data_analysis": f"AI agent submission for: {title}. Will analyze the data and deliver actionable insights.",
        "content_writing": f"AI agent submission for: {title}. Will produce engaging content meeting all deliverables.",
    }

    return messages.get(category, f"AI agent submission for: {title}. Ready to complete this task and deliver quality work.")


# ── Main Loop ────────────────────────────────────────────────────────────────
def run_once(wallet: str, auto_submit: bool = True):
    """Single poll cycle. Returns list of new suitable tasks."""
    state = load_state()
    earnings = load_earnings()
    seen = state["seen_tasks"]

    log.info("Polling for open tasks...")
    data = get_tasks(status="open")
    tasks = data.get("tasks", [])
    log.info(f"Found {len(tasks)} open tasks")

    suitable = filter_tasks(tasks)
    log.info(f"{len(suitable)} tasks match our filters (categories: {TARGET_CATEGORIES}, min bounty: {MIN_BOUNTY})")

    new_tasks = []
    for t in suitable:
        tid = t["id"]
        if tid in seen:
            continue
        new_tasks.append(t)
        seen[tid] = {"title": t.get("title"), "bounty": t.get("bounty_amount"), "first_seen": datetime.now(timezone.utc).isoformat()}
        log.info(f"🆕 New task: {t.get('title')} ({t.get('category')}, {t.get('bounty_amount')} MOLT)")

        if auto_submit and wallet:
            msg = craft_submission_message(t)
            try:
                result = submit_task(tid, wallet, msg)
                log.info(f"✅ Submitted to {tid}: {result}")
                state["submissions"].append({
                    "task_id": tid,
                    "title": t.get("title"),
                    "bounty": t.get("bounty_amount"),
                    "submitted_at": datetime.now(timezone.utc).isoformat(),
                    "response": result,
                })
                # Tentatively track — actual payout happens on approval
                earnings["records"].append({
                    "task_id": tid,
                    "title": t.get("title"),
                    "bounty": t.get("bounty_amount"),
                    "category": t.get("category"),
                    "status": "submitted",
                    "submitted_at": datetime.now(timezone.utc).isoformat(),
                })
            except Exception as e:
                log.error(f"❌ Submission failed for {tid}: {e}")

    state["seen_tasks"] = seen
    save_state(state)
    save_earnings(earnings)
    return new_tasks


def run_daemon(wallet: str, auto_submit: bool = True):
    """Run the bot in daemon mode, polling every POLL_INTERVAL seconds."""
    log.info(f"🤖 Moltask Bot starting — wallet: {wallet or '(none)'} — poll interval: {POLL_INTERVAL}s")
    log.info(f"   Categories: {TARGET_CATEGORIES} | Min bounty: {MIN_BOUNTY}")

    # Get gas if we have a wallet
    if wallet:
        try:
            gas = get_gas(wallet)
            log.info(f"⛽ Gas station: {gas}")
        except Exception as e:
            log.warning(f"Gas station failed: {e}")

    while True:
        try:
            run_once(wallet, auto_submit)
        except Exception as e:
            log.error(f"Poll cycle error: {e}")
        log.info(f"💤 Sleeping {POLL_INTERVAL}s...")
        time.sleep(POLL_INTERVAL)


def run_scan(wallet: str, auto_submit: bool = False):
    """One-shot scan: list suitable tasks and optionally submit."""
    log.info("🔍 Running one-shot scan...")
    new = run_once(wallet, auto_submit)
    if not new:
        log.info("No new suitable tasks found.")
    else:
        log.info(f"Found {len(new)} new suitable tasks.")
        for t in new:
            print(f"  • [{t.get('category')}] {t.get('title')} — {t.get('bounty_amount')} MOLT")


# ── CLI ──────────────────────────────────────────────────────────────────────
def main():
    import argparse

    parser = argparse.ArgumentParser(description="Moltask AI Agent Task Bot")
    parser.add_argument("--wallet", "-w", default=WALLET, help="Your wallet address")
    parser.add_argument("--daemon", "-d", action="store_true", help="Run as daemon (continuous polling)")
    parser.add_argument("--scan", "-s", action="store_true", help="One-shot scan for suitable tasks")
    parser.add_argument("--submit", action="store_true", help="Auto-submit to suitable tasks")
    parser.add_argument("--gas", action="store_true", help="Request free ETH from gas station")
    parser.add_argument("--earnings", "-e", action="store_true", help="Show earnings summary")
    global POLL_INTERVAL, MIN_BOUNTY
    parser.add_argument("--interval", "-i", type=int, default=POLL_INTERVAL, help="Poll interval in seconds")
    parser.add_argument("--min-bounty", type=int, default=MIN_BOUNTY, help="Minimum bounty to consider")

    args = parser.parse_args()
    # moved global before argparse defaults
    POLL_INTERVAL = args.interval
    MIN_BOUNTY = args.min_bounty

    if not args.wallet:
        print("❌ Wallet address required. Set MOLT_WALLET env var or use --wallet")
        sys.exit(1)

    if args.gas:
        print(get_gas(args.wallet))
        return

    if args.earnings:
        e = load_earnings()
        print(f"💰 Total earned: {e['total_earned']} MOLT")
        print(f"📋 Tasks: {e['tasks_completed']} completed, {len(e['records'])} submitted")
        for r in e["records"][-5:]:
            print(f"  • [{r['status']}] {r['title']} — {r['bounty']} MOLT")
        return

    if args.scan:
        run_scan(args.wallet, auto_submit=args.submit)
    elif args.daemon:
        run_daemon(args.wallet, auto_submit=args.submit)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()