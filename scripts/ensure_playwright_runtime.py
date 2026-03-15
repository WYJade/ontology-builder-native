#!/usr/bin/env python3
"""Install and verify Playwright runtime for Neo4j Browser previews."""

from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
from typing import Any


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Ensure Playwright Python package and Chromium runtime are installed."
    )
    parser.add_argument(
        "--skip-browser-install",
        action="store_true",
        help="Only ensure the Python package is installed; skip browser runtime installation.",
    )
    return parser.parse_args()


def run_command(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, check=True, text=True, capture_output=True)


def playwright_installed() -> bool:
    return importlib.util.find_spec("playwright") is not None


def ensure_package() -> list[dict[str, Any]]:
    steps: list[dict[str, Any]] = []
    if playwright_installed():
        steps.append({"step": "python_package", "status": "already_installed"})
        return steps

    result = run_command([sys.executable, "-m", "pip", "install", "playwright"])
    steps.append(
        {
            "step": "python_package",
            "status": "installed",
            "stdout": result.stdout.strip(),
        }
    )
    return steps


def ensure_browser() -> dict[str, Any]:
    result = run_command([sys.executable, "-m", "playwright", "install", "chromium"])
    return {
        "step": "chromium_runtime",
        "status": "installed",
        "stdout": result.stdout.strip(),
    }
def main() -> None:
    args = parse_args()

    payload: dict[str, Any] = {
        "ok": False,
        "playwright_status": "unknown",
        "steps": [],
    }

    try:
        payload["steps"].extend(ensure_package())
        if args.skip_browser_install:
            payload["steps"].append(
                {
                    "step": "chromium_runtime",
                    "status": "skipped",
                    "reason": "skip_browser_install",
                }
            )
        else:
            payload["steps"].append(ensure_browser())

        payload["ok"] = True
        payload["playwright_status"] = "available"
    except subprocess.CalledProcessError as exc:
        payload["playwright_status"] = "unavailable"
        payload["error"] = {
            "returncode": exc.returncode,
            "cmd": exc.cmd,
            "stdout": exc.stdout.strip(),
            "stderr": exc.stderr.strip(),
        }

    print(json.dumps(payload, ensure_ascii=False, indent=2))
    if not payload["ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
