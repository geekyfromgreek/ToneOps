"""Standalone zero-credit keepalive script for the ToneOps backend.

Pings ONLY the /health endpoint (never calls Sarvam APIs or spends credits).

Usage:
    .venv/bin/python scripts/keepalive.py https://your-backend.onrender.com
"""

from __future__ import annotations

import sys
import time

import httpx


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python scripts/keepalive.py <BACKEND_BASE_URL> [INTERVAL_SEC]")
        return 1

    base_url = sys.argv[1].rstrip("/")
    interval = int(sys.argv[2]) if len(sys.argv) >= 3 else 540
    target = f"{base_url}/health"

    print(f"Keepalive started: pinging {target} every {interval}s (0 credits used)")
    with httpx.Client(timeout=15.0) as client:
        while True:
            try:
                resp = client.get(target)
                print(f"[{time.strftime('%H:%M:%S')}] GET {target} -> {resp.status_code}")
            except httpx.HTTPError as exc:
                print(f"[{time.strftime('%H:%M:%S')}] Ping error: {exc}")
            time.sleep(interval)


if __name__ == "__main__":
    raise SystemExit(main())
