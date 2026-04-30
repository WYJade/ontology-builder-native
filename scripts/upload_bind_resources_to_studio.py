from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

import httpx

from studio_sync_common import (
    build_upload_manifest,
    collect_resource_files,
    normalize_api_base_url,
    resolve_ontology_base_id,
    unwrap_response,
    write_state,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Upload local resource files to Studio and bind them to an ontology base.")
    parser.add_argument("--api-base-url", required=True)
    parser.add_argument("--client-code", default=None, help="Deprecated. Prefer ONTOLOGY_STUDIO_CLIENT_CODE.")
    parser.add_argument("--path", action="append", dest="paths", default=[], help="Local file or directory path. Repeatable.")
    parser.add_argument("--ontology-base-id", default=None)
    parser.add_argument("--state-file", default="ontology-work/state/studio-sync.json")
    parser.add_argument("--workdir", default=".")
    args = parser.parse_args()

    try:
        ontology_base_id = resolve_ontology_base_id(args.ontology_base_id, args.state_file)
        files = collect_resource_files(args.paths, workdir=args.workdir)
        if not files:
            raise ValueError("No resource files found to upload")

        api_base_url = normalize_api_base_url(args.api_base_url)
        client_code = (args.client_code or os.environ.get("ONTOLOGY_STUDIO_CLIENT_CODE") or "").strip()
        if not client_code:
            raise RuntimeError("Missing ONTOLOGY_STUDIO_CLIENT_CODE.")
        headers = {"X-Ontology-Studio-Client-Code": client_code}
        manifest = build_upload_manifest(files)
        multipart_files = []
        handles = []
        try:
            for item in files:
                handle = Path(item["local_path"]).open("rb")
                handles.append(handle)
                multipart_files.append(
                    (
                        "files",
                        (
                            item["name"],
                            handle,
                            item.get("mime_type") or "application/octet-stream",
                        ),
                    )
                )
            with httpx.Client(timeout=1800.0) as client:
                response = client.post(
                    f"{api_base_url}/api/v1/ontology-builder/resources/upload-bind",
                    headers=headers,
                    data={
                        "ontology_base_id": str(ontology_base_id),
                        "manifest_json": json.dumps({"files": manifest}, ensure_ascii=False),
                    },
                    files=multipart_files,
                )
            response.raise_for_status()
        finally:
            for handle in handles:
                handle.close()

        data = unwrap_response(response.json())
        if not isinstance(data, dict):
            raise RuntimeError("Studio did not return a resource upload result")
        state_patch = {
            "resource_upload": {
                "status": "succeeded",
                "ontology_base_id": str(ontology_base_id),
                "workspace_target_path": data.get("workspace_target_path"),
                "uploaded_files": data.get("uploaded_files") or [],
                "resources": data.get("resources") or [],
                "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            }
        }
        state = write_state(args.state_file, state_patch)
        print(json.dumps({"ok": True, "result": data, "state_file": args.state_file, "state": state}, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
