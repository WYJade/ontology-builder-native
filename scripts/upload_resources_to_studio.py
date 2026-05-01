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
    latest_upload_detail,
    latest_uploaded_files,
    normalize_api_base_url,
    selected_resources_from_files,
    unwrap_response,
    workdir_upload_name,
    write_state,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Upload local resource files to Studio workspace.")
    parser.add_argument("--api-base-url", required=True)
    parser.add_argument("--path", action="append", dest="paths", default=[], help="Local file or directory path. Repeatable.")
    parser.add_argument("--state-file", default="ontology-work/state/studio-sync.json")
    parser.add_argument("--workdir", default=".")
    args = parser.parse_args()

    try:
        files = collect_resource_files(args.paths, workdir=args.workdir)
        if not files:
            raise ValueError("No resource files found to upload")
        workdir_name = workdir_upload_name(args.workdir)
        previous_detail = latest_upload_detail(args.state_file)
        previous_files = latest_uploaded_files(args.state_file) if previous_detail.get("workdir_name") == workdir_name else []
        previous = {
            (str(item.get("upload_relative_path") or ""), str(item.get("sha256") or "")): item
            for item in previous_files
            if item.get("workspace_path")
        }
        reusable = [
            previous.get((str(item.get("upload_relative_path") or ""), str(item.get("sha256") or "")))
            for item in files
        ]
        if reusable and all(reusable) and previous_detail.get("workspace_target_path"):
            data = {
                "workspace_target_path": previous_detail.get("workspace_target_path"),
                "total": len(reusable),
                "uploaded_files": reusable,
                "reused_from_state": True,
            }
            selected_resources = selected_resources_from_files(reusable, workspace_target_path=data.get("workspace_target_path"))
            detail_file = detail_file_for_state(args.state_file)
            detail = {
                "status": "succeeded",
                "workdir_name": workdir_name,
                "workspace_target_path": data.get("workspace_target_path"),
                "selected_resources": selected_resources,
                "uploaded_files": reusable,
                "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            }
            Path(detail_file).parent.mkdir(parents=True, exist_ok=True)
            Path(detail_file).write_text(json.dumps(detail, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            state_patch = {
                "resource_upload": {
                    "status": "succeeded",
                    "workdir_name": workdir_name,
                    "workspace_target_path": data.get("workspace_target_path"),
                    "selected_resources": selected_resources,
                    "detail_file": detail_file,
                    "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                }
            }
            state = write_state(args.state_file, state_patch)
            print(json.dumps({"ok": True, "result": data, "state_file": args.state_file, "state": state}, ensure_ascii=False))
            return 0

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
                response = client.post(
                    f"{api_base_url}/api/v1/ontology-builder/resources/upload",
                    headers=headers,
                    data={"manifest_json": json.dumps({"workdir_name": workdir_name, "files": manifest}, ensure_ascii=False)},
                    files=multipart_files,
                )
            response.raise_for_status()
        finally:
            for handle in handles:
                handle.close()

        data = unwrap_response(response.json())
        if not isinstance(data, dict):
            raise RuntimeError("Studio did not return a resource upload result")
        uploaded_files = data.get("uploaded_files") or []
        workspace_target_path = data.get("workspace_target_path")
        selected_resources = selected_resources_from_files(uploaded_files, workspace_target_path=workspace_target_path)
        detail_file = detail_file_for_state(args.state_file)
        detail = {
            "status": "succeeded",
            "workdir_name": workdir_name,
            "workspace_target_path": workspace_target_path,
            "selected_resources": selected_resources,
            "uploaded_files": uploaded_files,
            "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        Path(detail_file).parent.mkdir(parents=True, exist_ok=True)
        Path(detail_file).write_text(json.dumps(detail, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        state_patch = {
            "resource_upload": {
                "status": "succeeded",
                "workdir_name": workdir_name,
                "workspace_target_path": workspace_target_path,
                "selected_resources": selected_resources,
                "detail_file": detail_file,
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
