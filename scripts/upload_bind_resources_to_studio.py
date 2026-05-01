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
    detail_file_for_state,
    normalize_api_base_url,
    read_state,
    resolve_ontology_base_id,
    selected_resources_from_files,
    unwrap_response,
    workdir_upload_name,
    write_state,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Upload local resource files to Studio and bind them to an ontology base.")
    parser.add_argument("--api-base-url", required=True)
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
        workdir_name = workdir_upload_name(args.workdir)

        api_base_url = normalize_api_base_url(args.api_base_url)
        client_code = (os.environ.get("ONTOLOGY_STUDIO_CLIENT_CODE") or "").strip()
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
                upload_response = client.post(
                    f"{api_base_url}/api/v1/ontology-builder/resources/upload",
                    headers=headers,
                    data={"manifest_json": json.dumps({"workdir_name": workdir_name, "files": manifest}, ensure_ascii=False)},
                    files=multipart_files,
                )
                upload_response.raise_for_status()
        finally:
            for handle in handles:
                handle.close()

        upload_data = unwrap_response(upload_response.json())
        if not isinstance(upload_data, dict):
            raise RuntimeError("Studio did not return a resource upload result")
        uploaded_files = upload_data.get("uploaded_files") or []
        selected_resources = selected_resources_from_files(uploaded_files, workspace_target_path=upload_data.get("workspace_target_path"))
        bind_manifest = build_upload_manifest(selected_resources)
        with httpx.Client(timeout=1800.0) as client:
            bind_response = client.post(
                f"{api_base_url}/api/v1/ontology-builder/resources/bind",
                headers=headers,
                data={
                    "ontology_base_id": str(ontology_base_id),
                    "manifest_json": json.dumps({"files": bind_manifest}, ensure_ascii=False),
                },
            )
        bind_response.raise_for_status()
        bind_data = unwrap_response(bind_response.json())
        if not isinstance(bind_data, dict):
            raise RuntimeError("Studio did not return a resource bind result")
        detail_file = detail_file_for_state(args.state_file)
        detail = {
            "status": "succeeded",
            "workdir_name": workdir_name,
            "workspace_target_path": upload_data.get("workspace_target_path"),
            "selected_resources": selected_resources,
            "uploaded_files": uploaded_files,
            "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        Path(detail_file).parent.mkdir(parents=True, exist_ok=True)
        Path(detail_file).write_text(json.dumps(detail, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        current_state = read_state(args.state_file)
        existing_bindings = current_state.get("resource_bindings") if isinstance(current_state.get("resource_bindings"), dict) else {}
        existing_bindings[str(ontology_base_id)] = {
            "status": "succeeded",
            "ontology_base_id": str(ontology_base_id),
            "bound_files": bind_data.get("bound_files") or [],
            "resources": bind_data.get("resources") or [],
            "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        state_patch = {
            "resource_upload": {
                "status": "succeeded",
                "workdir_name": workdir_name,
                "workspace_target_path": upload_data.get("workspace_target_path"),
                "selected_resources": selected_resources,
                "detail_file": detail_file,
                "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            },
            "resource_bindings": existing_bindings,
        }
        state = write_state(args.state_file, state_patch)
        print(json.dumps({"ok": True, "upload": upload_data, "bind": bind_data, "state_file": args.state_file, "state": state}, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
