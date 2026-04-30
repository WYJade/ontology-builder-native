from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
from typing import Any

_NATIVE_ROOT = Path(__file__).resolve().parents[2]
_SCRIPTS_DIR = _NATIVE_ROOT / "scripts"
_DEFAULT_TIMEOUT_SECONDS = 600
_JOB_INITIAL_WAIT_SECONDS = 1.0


class LocalToolError(RuntimeError):
    pass


class LocalJobStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._jobs: dict[str, dict[str, Any]] = {}

    def start(
        self,
        *,
        script_name: str,
        command: list[str],
        timeout_seconds: int | None,
    ) -> dict[str, Any]:
        job_id = uuid.uuid4().hex
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        process = subprocess.Popen(
            command,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=os.name != "nt",
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0,
        )
        job = {
            "job_id": job_id,
            "script": script_name,
            "command": _mask_command(command),
            "status": "running",
            "ok": None,
            "returncode": None,
            "stdout": None,
            "stderr": "",
            "error": None,
            "created_at": now,
            "started_at": now,
            "finished_at": None,
            "_process": process,
            "_timeout_seconds": timeout_seconds,
        }
        with self._lock:
            self._jobs[job_id] = job

        thread = threading.Thread(target=self._wait_for_process, args=(job_id,), daemon=True)
        thread.start()
        return self.get(job_id) or {}

    def _wait_for_process(self, job_id: str) -> None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return
            process: subprocess.Popen[str] = job["_process"]
            timeout_seconds = job["_timeout_seconds"]

        try:
            stdout, stderr = process.communicate(timeout=timeout_seconds)
            returncode = process.returncode
            patch = {
                "status": "succeeded" if returncode == 0 else "failed",
                "ok": returncode == 0,
                "returncode": returncode,
                "stdout": _parse_stdout(stdout),
                "stderr": (stderr or "").strip(),
            }
        except subprocess.TimeoutExpired as exc:
            _terminate_process_tree(process)
            stdout, stderr = process.communicate()
            timeout_label = "without timeout" if timeout_seconds is None else f"after {timeout_seconds} seconds"
            patch = {
                "status": "failed",
                "ok": False,
                "returncode": process.returncode,
                "stdout": _parse_stdout(stdout or exc.stdout or ""),
                "stderr": (stderr or exc.stderr or "").strip(),
                "error": f"Local script timed out {timeout_label}",
            }

        patch["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        with self._lock:
            current = self._jobs.get(job_id)
            if current:
                current.update(patch)
                current.pop("_process", None)
                current.pop("_timeout_seconds", None)

    def get(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return None
            return self._public(job)

    def list(self) -> list[dict[str, Any]]:
        with self._lock:
            return [self._public(job) for job in sorted(self._jobs.values(), key=lambda item: item["created_at"], reverse=True)]

    def cancel(self, job_id: str) -> dict[str, Any] | None:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job:
                return None
            process = job.get("_process")
            if job.get("status") != "running" or process is None:
                return self._public(job)
            _terminate_process_tree(process)
            job["status"] = "cancelling"
            return self._public(job)

    @staticmethod
    def _public(job: dict[str, Any]) -> dict[str, Any]:
        return {key: value for key, value in job.items() if not key.startswith("_")}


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


def _terminate_process_tree(process: subprocess.Popen[str]) -> None:
    if process.poll() is not None:
        return
    try:
        if os.name == "nt":
            process.terminate()
        else:
            os.killpg(process.pid, signal.SIGTERM)
    except Exception:
        process.terminate()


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


_JOB_STORE = LocalJobStore()


def start_script_job(
    script_name: str,
    args: list[str],
    timeout_seconds: int | None = None,
    *,
    initial_wait_seconds: float = _JOB_INITIAL_WAIT_SECONDS,
) -> dict[str, Any]:
    script = script_path(script_name)
    command = [sys.executable, str(script), *args]
    job = _JOB_STORE.start(script_name=script_name, command=command, timeout_seconds=timeout_seconds)
    job_id = str(job.get("job_id") or "")
    if initial_wait_seconds > 0:
        deadline = time.monotonic() + initial_wait_seconds
        while time.monotonic() < deadline:
            current = _JOB_STORE.get(job_id)
            if current and current.get("status") != "running":
                current["background"] = False
                return current
            time.sleep(0.05)
    job["background"] = True
    job["message"] = "Local job is running in the adapter background. Poll builder_get_local_job with this job_id."
    return job


def get_local_job(job_id: str) -> dict[str, Any]:
    job = _JOB_STORE.get(str(job_id or "").strip())
    if not job:
        return {"ok": False, "error": "Local job not found", "job_id": job_id}
    job["ok"] = job.get("ok") if job.get("status") != "running" else True
    return job


def list_local_jobs() -> dict[str, Any]:
    return {"ok": True, "jobs": _JOB_STORE.list()}


def cancel_local_job(job_id: str) -> dict[str, Any]:
    job = _JOB_STORE.cancel(str(job_id or "").strip())
    if not job:
        return {"ok": False, "error": "Local job not found", "job_id": job_id}
    job["ok"] = True
    return job


def add_optional(args: list[str], flag: str, value: Any) -> None:
    if value is None or value == "":
        return
    args.extend([flag, str(value)])
