#!/usr/bin/env python3
"""Check local runtime dependencies without installing anything."""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import argparse
from pathlib import Path
from typing import Any


NEO4J_IMAGE = "neo4j:2026.02.2"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Check local runtime dependencies without installing anything.")
    parser.add_argument(
        "--scope",
        choices=("python", "neo4j", "browser", "all"),
        default="all",
        help="Dependency group to check.",
    )
    return parser.parse_args()


def check_python() -> dict[str, Any]:
    version = sys.version_info
    ok = version >= (3, 10)
    return {
        "name": "python",
        "ok": ok,
        "version": f"{version.major}.{version.minor}.{version.micro}",
        "required": ">=3.10",
    }


def check_python_package(package: str, name: str | None = None) -> dict[str, Any]:
    return {
        "name": name or package,
        "ok": importlib.util.find_spec(package) is not None,
        "type": "python_package",
        "package": package,
    }


def check_docker() -> dict[str, Any]:
    executable = shutil.which("docker")
    result: dict[str, Any] = {
        "name": "docker",
        "ok": False,
        "cli_found": bool(executable),
        "daemon_available": False,
    }
    if executable:
        result["executable"] = executable
        completed = subprocess.run(
            [executable, "info", "--format", "{{json .ServerVersion}}"],
            check=False,
            text=True,
            capture_output=True,
            timeout=15,
        )
        result["daemon_available"] = completed.returncode == 0
        if completed.returncode == 0:
            result["server_version"] = completed.stdout.strip().strip('"')
        else:
            result["error"] = (completed.stderr or completed.stdout).strip()
    result["ok"] = bool(result["cli_found"] and result["daemon_available"])
    return result


def check_neo4j_image() -> dict[str, Any]:
    executable = shutil.which("docker")
    result: dict[str, Any] = {
        "name": "neo4j_image",
        "ok": False,
        "type": "docker_image",
        "image": NEO4J_IMAGE,
    }
    if not executable:
        result["error"] = "Docker CLI is missing."
        return result
    completed = subprocess.run(
        [executable, "image", "inspect", NEO4J_IMAGE],
        check=False,
        text=True,
        capture_output=True,
        timeout=15,
    )
    result["ok"] = completed.returncode == 0
    if not result["ok"]:
        result["error"] = (completed.stderr or completed.stdout).strip()
    return result


def check_chromium() -> dict[str, Any]:
    result: dict[str, Any] = {
        "name": "chromium",
        "ok": False,
        "type": "playwright_browser",
        "installed": False,
        "launchable": False,
    }
    if importlib.util.find_spec("playwright") is None:
        result["error"] = "Playwright Python package is missing."
        return result
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as playwright:
            executable_path = Path(playwright.chromium.executable_path)
            result["executable_path"] = str(executable_path)
            result["installed"] = executable_path.is_file()
            if result["installed"]:
                browser = playwright.chromium.launch(headless=True)
                browser.close()
                result["launchable"] = True
    except Exception as exc:
        result["error"] = str(exc)
    result["ok"] = bool(result["installed"] and result["launchable"])
    return result


def main() -> int:
    args = parse_args()
    checks = [check_python()]
    if args.scope in {"neo4j", "all"}:
        checks.extend(
            [
                check_docker(),
                check_python_package("neo4j", "neo4j_driver"),
                check_neo4j_image(),
            ]
        )
    if args.scope in {"browser", "all"}:
        checks.extend(
            [
                check_python_package("playwright"),
                check_chromium(),
            ]
        )
    missing = [item["name"] for item in checks if not item.get("ok")]
    payload = {
        "ok": not missing,
        "scope": args.scope,
        "checks": checks,
        "missing": missing,
        "message": "Runtime check only. This script never installs dependencies.",
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
