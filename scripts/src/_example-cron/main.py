#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["httpx2"]
# ///
"""Example cron script: fetches a URL and keeps a run counter in /state."""

from pathlib import Path

import httpx2

counter = Path("/state/runs")
runs = int(counter.read_text()) + 1 if counter.exists() else 1
counter.write_text(str(runs))

r = httpx2.get("https://example.com", timeout=10)
print(f"run #{runs}: example.com -> HTTP {r.status_code}")
