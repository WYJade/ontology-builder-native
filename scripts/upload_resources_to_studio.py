from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path
from typing import Any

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


def _file_key(item: dict[str, Any]) -> tuple[str, str]:
    return (str(item.get("upload_relative_path") or ""), str(item.get("sha256") or ""))


def _file_path_key(item: dict[str, Any]) -> str:
    return str(item.get("upload_relative_path") or "")


def _write_upload_state(
    *,
    state_file: str,
    workdir_name: str,
    workspace_target_path: str | None,
    selected_resources: list[dict[str, Any]],
    uploaded_files: list[dict[str, Any]],
) -> str:
    detail_file = detail_file_for_state(state_file)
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
    write_state(state_file, state_patch)
    return detail_file


def _print_result(
    *,
    status: str,
    reused_from_state: bool,
    workspace_target_path: str | None,
    selected_resources: list[dict[str, Any]],
    uploaded_files: list[dict[str, Any]],
    detail_file: str,
    state_file: str,
    uploaded_now_total: int,
    reused_file_total: int,
) -> None:
    print(
        json.dumps(
            {
                "ok": True,
                "result": {
                    "status": status,
                    "reused_from_state": reused_from_state,
                    "workspace_target_path": workspace_target_path,
                    "selected_total": len(selected_resources),
                    "file_total": len(uploaded_files),
                    "uploaded_now_total": uploaded_now_total,
                    "reused_file_total": reused_file_total,
                    "selected_resources": selected_resources,
                    "detail_file": detail_file,
                },
                "state_file": state_file,
            },
            ensure_ascii=False,
        )
    )


def _upload_files(
    *,
    api_base_url: str,
    client_code: str,
    workdir_name: str,
    files: list[dict[str, Any]],
) -> dict[str, Any]:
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
    return data


def main() -> int:
    parser = argparse.ArgumentParser(description="Upload local resource files to Studio workspace.")
    parser.add_argument("--api-base-url", required=True)
    parser.add_argument("--path", action="append", dest="paths", default=[], help="Local file or directory path. Repeatable.")
    parser.add_argument("--state-file", default="ontology-work/state/studio-sync.json")
    parser.add_argument("--workdir", default=".")
    parser.add_argument("--force-upload", action="store_true", help="Upload again even when local state has an exact reusable upload.")
    args = parser.parse_args()

    try:
        files = collect_resource_files(args.paths, workdir=args.workdir)
        if not files:
            raise ValueError("No resource files found to upload")
        workdir_name = workdir_upload_name(args.workdir)
        previous_detail = latest_upload_detail(args.state_file)
        previous_files = latest_uploaded_files(args.state_file) if previous_detail.get("workdir_name") == workdir_name else []
        previous_by_key = {
            _file_key(item): item
            for item in previous_files
            if item.get("workspace_path")
        }
        previous_by_path = {
            _file_path_key(item): item
            for item in previous_files
            if item.get("workspace_path") and _file_path_key(item)
        }
        workspace_target_path = previous_detail.get("workspace_target_path")
        can_consider_previous = (
            not args.force_upload
            and previous_detail.get("workdir_name") == workdir_name
            and bool(workspace_target_path)
        )
        reused_files: list[dict[str, Any]] = []
        upload_candidates: list[dict[str, Any]] = []
        changed_paths: list[str] = []

        if can_consider_previous:
            for item in files:
                exact = previous_by_key.get(_file_key(item))
                if exact:
                    reused_files.append(exact)
                    continue
                previous_same_path = previous_by_path.get(_file_path_key(item))
                if previous_same_path:
                    changed_paths.append(_file_path_key(item))
                    continue
                upload_candidates.append(item)
        else:
            upload_candidates = files

        if changed_paths:
            raise RuntimeError(
                "Local resource content changed at existing Studio workspace path(s): "
                + ", ".join(changed_paths[:10])
                + (f" ... and {len(changed_paths) - 10} more" if len(changed_paths) > 10 else "")
                + ". Studio Resource Library does not overwrite existing files at the same path; "
                "rename or move changed files before uploading."
            )

        if can_consider_previous and not upload_candidates:
            selected_resources = selected_resources_from_files(reused_files, workspace_target_path=workspace_target_path)
            detail_file = _write_upload_state(
                state_file=args.state_file,
                workdir_name=workdir_name,
                workspace_target_path=workspace_target_path,
                selected_resources=selected_resources,
                uploaded_files=reused_files,
            )
            _print_result(
                status="reused",
                reused_from_state=True,
                workspace_target_path=workspace_target_path,
                selected_resources=selected_resources,
                uploaded_files=reused_files,
                detail_file=detail_file,
                state_file=args.state_file,
                uploaded_now_total=0,
                reused_file_total=len(reused_files),
            )
            return 0

        api_base_url = normalize_api_base_url(args.api_base_url)
        client_code = (os.environ.get("ONTOLOGY_STUDIO_CLIENT_CODE") or "").strip()
        if not client_code:
            raise RuntimeError("Missing ONTOLOGY_STUDIO_CLIENT_CODE.")
        data = _upload_files(
            api_base_url=api_base_url,
            client_code=client_code,
            workdir_name=workdir_name,
            files=upload_candidates,
        )
        uploaded_files = data.get("uploaded_files") or []
        if not isinstance(uploaded_files, list):
            raise RuntimeError("Studio did not return uploaded_files")
        workspace_target_path = data.get("workspace_target_path") or workspace_target_path
        uploaded_by_path = {_file_path_key(item): item for item in uploaded_files}
        merged_files = []
        for item in files:
            exact = previous_by_key.get(_file_key(item)) if can_consider_previous else None
            if exact:
                merged_files.append(exact)
            else:
                uploaded = uploaded_by_path.get(_file_path_key(item))
                if not uploaded:
                    raise RuntimeError(f"Studio upload result missing path: {_file_path_key(item)}")
                merged_files.append(uploaded)

        selected_resources = selected_resources_from_files(merged_files, workspace_target_path=workspace_target_path)
        detail_file = _write_upload_state(
            state_file=args.state_file,
            workdir_name=workdir_name,
            workspace_target_path=workspace_target_path,
            selected_resources=selected_resources,
            uploaded_files=merged_files,
        )
        _print_result(
            status="incremental_uploaded" if reused_files else "uploaded",
            reused_from_state=bool(reused_files),
            workspace_target_path=workspace_target_path,
            selected_resources=selected_resources,
            uploaded_files=merged_files,
            detail_file=detail_file,
            state_file=args.state_file,
            uploaded_now_total=len(uploaded_files),
            reused_file_total=len(reused_files),
        )
        return 0
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
