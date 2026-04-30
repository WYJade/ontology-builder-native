from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

import httpx

from studio_sync_common import normalize_api_base_url, unwrap_response, write_state


def _task_done(task: dict) -> bool:
    return str(task.get("status") or "").lower() in {"succeeded", "failed"}


def main() -> int:
    parser = argparse.ArgumentParser(description="Upload a local OntologyStudio import JSON and wait for import.")
    parser.add_argument("--api-base-url", required=True)
    parser.add_argument("--client-code", default=None, help="Deprecated. Prefer ONTOLOGY_STUDIO_CLIENT_CODE.")
    parser.add_argument("--import-file", required=True)
    parser.add_argument("--state-file", default="ontology-work/state/studio-sync.json")
    parser.add_argument("--wait", action="store_true", default=False)
    parser.add_argument("--timeout-seconds", type=int, default=1800)
    parser.add_argument("--poll-interval", type=float, default=2.0)
    args = parser.parse_args()

    import_file = Path(args.import_file).expanduser().resolve()
    if not import_file.is_file():
        print(json.dumps({"ok": False, "error": f"Import file not found: {import_file}"}, ensure_ascii=False))
        return 1

    api_base_url = normalize_api_base_url(args.api_base_url)
    client_code = (args.client_code or os.environ.get("ONTOLOGY_STUDIO_CLIENT_CODE") or "").strip()
    if not client_code:
        print(json.dumps({"ok": False, "error": "Missing ONTOLOGY_STUDIO_CLIENT_CODE."}, ensure_ascii=False))
        return 1
    headers = {"X-Ontology-Studio-Client-Code": client_code}

    try:
        with httpx.Client(timeout=1800.0) as client:
            with import_file.open("rb") as handle:
                response = client.post(
                    f"{api_base_url}/api/v1/ontology-builder/import/upload",
                    headers=headers,
                    files={"file": (import_file.name, handle, "application/json")},
                )
            response.raise_for_status()
            data = unwrap_response(response.json())
            task = (data or {}).get("task") if isinstance(data, dict) else None
            if not isinstance(task, dict):
                raise RuntimeError("Studio did not return an import task")

            if args.wait:
                task_id = task.get("id")
                deadline = time.monotonic() + args.timeout_seconds
                while task_id and not _task_done(task):
                    if time.monotonic() > deadline:
                        raise TimeoutError(f"Import task timed out: {task_id}")
                    time.sleep(max(0.5, args.poll_interval))
                    poll = client.get(
                        f"{api_base_url}/api/v1/ontology-builder/import/tasks/{task_id}",
                        headers=headers,
                    )
                    poll.raise_for_status()
                    task = unwrap_response(poll.json())

            state_patch = {
                "studio_import": {
                    "task": task,
                    "import_file": str(import_file),
                    "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                }
            }
            if task.get("new_ontology_base_id"):
                state_patch["ontology_base_id"] = str(task.get("new_ontology_base_id"))
            if task.get("new_version_id"):
                state_patch["version_id"] = str(task.get("new_version_id"))
            state = write_state(args.state_file, state_patch)

            ok = str(task.get("status") or "").lower() != "failed"
            print(json.dumps({"ok": ok, "task": task, "state_file": args.state_file, "state": state}, ensure_ascii=False))
            return 0 if ok else 1
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
