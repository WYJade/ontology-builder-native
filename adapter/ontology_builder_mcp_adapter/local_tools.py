from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

_NATIVE_ROOT = Path(__file__).resolve().parents[2]
_SCRIPTS_DIR = _NATIVE_ROOT / "scripts"
_DEFAULT_TIMEOUT_SECONDS = 600


class LocalToolError(RuntimeError):
    pass


def script_path(name: str) -> Path:
    path = (_SCRIPTS_DIR / name).resolve()
    if not path.is_file() or _SCRIPTS_DIR.resolve() not in path.parents:
        raise LocalToolError(f"Local script not found: {name}")
    return path


def _mask_command(command: list[str]) -> list[str]:
    masked: list[str] = []
    mask_next = False
    for item in command:
        if mask_next:
            masked.append("***")
            mask_next = False
            continue
        masked.append(item)
        if item in {"--password", "--token", "--client-code"}:
            mask_next = True
    return masked


def _parse_stdout(stdout: str) -> Any:
    text = stdout.strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


def run_script(script_name: str, args: list[str], timeout_seconds: int | None = _DEFAULT_TIMEOUT_SECONDS) -> dict[str, Any]:
    script = script_path(script_name)
    command = [sys.executable, str(script), *args]
    try:
        completed = subprocess.run(
            command,
            check=False,
            text=True,
            capture_output=True,
            timeout=timeout_seconds,
        )
    except subprocess.TimeoutExpired as exc:
        timeout_label = "without timeout" if timeout_seconds is None else f"after {timeout_seconds} seconds"
        return {
            "ok": False,
            "script": script_name,
            "command": _mask_command(command),
            "error": f"Local script timed out {timeout_label}",
            "stdout": exc.stdout or "",
            "stderr": exc.stderr or "",
        }

    return {
        "ok": completed.returncode == 0,
        "script": script_name,
        "command": _mask_command(command),
        "returncode": completed.returncode,
        "stdout": _parse_stdout(completed.stdout),
        "stderr": completed.stderr.strip(),
    }


def add_optional(args: list[str], flag: str, value: Any) -> None:
    if value is None or value == "":
        return
    args.extend([flag, str(value)])
