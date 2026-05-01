from __future__ import annotations

import argparse
import json
import os
import time

import httpx

from studio_sync_common import (
    build_upload_manifest,
    latest_uploaded_files,
    normalize_api_base_url,
    read_state,
    resolve_ontology_base_id,
    unwrap_response,
    write_state,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Bind uploaded Studio workspace resources to an ontology base.")
    parser.add_argument("--api-base-url", required=True)
    parser.add_argument("--client-code", default=None, help="Deprecated. Prefer ONTOLOGY_STUDIO_CLIENT_CODE.")
    parser.add_argument("--ontology-base-id", default=None)
    parser.add_argument("--state-file", default="ontology-work/state/studio-sync.json")
    args = parser.parse_args()

    try:
        ontology_base_id = resolve_ontology_base_id(args.ontology_base_id, args.state_file)
        uploaded_files = latest_uploaded_files(args.state_file)
        if not uploaded_files:
            raise ValueError("No uploaded resources found in state. Run resource-upload upload first.")

        api_base_url = normalize_api_base_url(args.api_base_url)
        client_code = (args.client_code or os.environ.get("ONTOLOGY_STUDIO_CLIENT_CODE") or "").strip()
        if not client_code:
            raise RuntimeError("Missing ONTOLOGY_STUDIO_CLIENT_CODE.")
        headers = {"X-Ontology-Studio-Client-Code": client_code}
        manifest = build_upload_manifest(uploaded_files)
        with httpx.Client(timeout=1800.0) as client:
            response = client.post(
                f"{api_base_url}/api/v1/ontology-builder/resources/bind",
                headers=headers,
                data={
                    "ontology_base_id": str(ontology_base_id),
                    "manifest_json": json.dumps({"files": manifest}, ensure_ascii=False),
                },
            )
        response.raise_for_status()
        data = unwrap_response(response.json())
        if not isinstance(data, dict):
            raise RuntimeError("Studio did not return a resource bind result")

        state_key = str(ontology_base_id)
        state_patch = {
            "resource_bindings": {
                state_key: {
                    "status": "succeeded",
                    "ontology_base_id": state_key,
                    "bound_files": data.get("bound_files") or [],
                    "resources": data.get("resources") or [],
                    "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                }
            }
        }
        current_state = read_state(args.state_file)
        existing_bindings = current_state.get("resource_bindings") if isinstance(current_state.get("resource_bindings"), dict) else {}
        existing_bindings.update(state_patch["resource_bindings"])
        state = write_state(args.state_file, {"resource_bindings": existing_bindings})
        print(json.dumps({"ok": True, "result": data, "state_file": args.state_file, "state": state}, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
