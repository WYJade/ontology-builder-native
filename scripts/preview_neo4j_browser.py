#!/usr/bin/env python3
"""Open Neo4j Browser with Playwright and execute a preview Cypher query."""

from __future__ import annotations

import argparse
import json
from urllib.parse import urlparse


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Preview Neo4j data in Neo4j Browser with Playwright."
    )
    parser.add_argument("--browser-url", required=True, help="Neo4j Browser URL.")
    parser.add_argument("--bolt-uri", help="Optional Neo4j bolt URI for login form.")
    parser.add_argument("--username", help="Optional Neo4j username for login form.")
    parser.add_argument("--password", help="Optional Neo4j password for login form.")
    parser.add_argument("--cypher", required=True, help="Read-only Cypher query to run in Neo4j Browser.")
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Run browser in headless mode. Default is headed for user preview.",
    )
    return parser.parse_args()


def normalize_hostname(bolt_uri: str | None) -> str | None:
    if not bolt_uri:
        return None
    parsed = urlparse(bolt_uri)
    if parsed.netloc:
        return parsed.netloc
    return bolt_uri if "://" not in bolt_uri else None


def body_has_result_signal(body_text: str) -> bool:
    signals = [
        "Started streaming",
        "completed after",
        "Results overview",
        "No records returned",
        "Graph",
        "Table",
        "RAW",
    ]
    return any(signal in body_text for signal in signals)


def body_has_error_signal(body_text: str) -> bool:
    signals = [
        "Neo.ClientError",
        "Invalid input",
        "Variable `",
        "SyntaxError",
        "Query cannot conclude",
        "Type mismatch",
        "Relationship type",
    ]
    return any(signal in body_text for signal in signals)


def main() -> None:
    args = parse_args()
    cypher = args.cypher.strip()
    if not cypher:
        raise SystemExit("cypher is required.")

    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise SystemExit(
            "Playwright is not installed. Run scripts/ensure_playwright_runtime.py first."
        ) from exc

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=args.headless)
        page = browser.new_page()
        page.goto(args.browser_url, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(1500)

        dialog = page.locator("[role='dialog']").first
        if dialog.count() > 0 and dialog.is_visible():
            hostname = normalize_hostname(args.bolt_uri)
            if hostname:
                dialog.locator("input[name='hostname']").first.fill(hostname)
            if args.username:
                dialog.locator("input[name='username']").first.fill(args.username)
            if args.password:
                dialog.locator("input[name='password']").first.fill(args.password)
            dialog.locator("button:has-text('Connect')").first.click(force=True)
            page.wait_for_timeout(2000)
            page.keyboard.press("Escape")
            page.wait_for_timeout(300)

        editor = page.locator(".cm-content").first
        if editor.count() == 0:
            raise SystemExit("Could not locate a Cypher editor in Neo4j Browser.")
        editor.click(force=True)
        page.keyboard.press("Meta+A")
        page.keyboard.press("Control+A")
        page.keyboard.press("Backspace")
        page.keyboard.insert_text(cypher)

        run_button = page.locator("[data-testid='run-button']").first
        if run_button.count() == 0:
            raise SystemExit("Could not locate the Run button in Neo4j Browser.")
        run_button.click(force=True)
        page.keyboard.press("Shift+Enter")
        page.wait_for_timeout(2500)

        body_text = page.locator("body").inner_text()
        if body_has_error_signal(body_text):
            raise SystemExit("Neo4j Browser reported a query error after execution.")
        if not body_has_result_signal(body_text):
            raise SystemExit("Query execution did not reach a detectable completed state in Neo4j Browser.")

        print(
            json.dumps(
                {
                    "ok": True,
                    "browser_url": args.browser_url,
                    "cypher": cypher,
                },
                ensure_ascii=False,
                indent=2,
            ),
            flush=True,
        )
        if args.headless:
            browser.close()
        else:
            page.wait_for_timeout(86_400_000)


if __name__ == "__main__":
    main()
