from __future__ import annotations

import argparse
import json
import os
import time

import httpx

from studio_sync_common import (
    build_upload_manifest,
    latest_selected_resources,
    normalize_api_base_url,
    normalize_workspace_path,
    read_state,
    resolve_ontology_base_id,
    unwrap_response,
    write_state,
)


def resource_path(resource: dict) -> str:
    config = resource.get("config") if isinstance(resource.get("config"), dict) else {}
    return normalize_workspace_path(config.get("path"))


def resource_needs_refresh(resource: dict, item: dict) -> bool:
    config = resource.get("config") if isinstance(resource.get("config"), dict) else {}
    checks = {
        "upload_relative_path": normalize_workspace_path(item.get("upload_relative_path")),
        "sha256": str(item.get("sha256") or ""),
        "source_kind": str(item.get("source_kind") or ""),
    }
    for key, expected in checks.items():
        current = normalize_workspace_path(config.get(key)) if key == "upload_relative_path" else str(config.get(key) or "")
        if current != expected:
            return True
    try:
        return int(config.get("size") or 0) != int(item.get("size") or 0)
    except (TypeError, ValueError):
        return True


def main() -> int:
    parser = argparse.ArgumentParser(description="Bind uploaded Studio workspace resources to an ontology base.")
    parser.add_argument("--api-base-url", required=True)
    parser.add_argument("--ontology-base-id", default=None)
    parser.add_argument("--state-file", default="ontology-work/state/studio-sync.json")
    args = parser.parse_args()

    try:
        ontology_base_id = resolve_ontology_base_id(args.ontology_base_id, args.state_file)
        selected_resources = latest_selected_resources(args.state_file)
        if not selected_resources:
            raise ValueError("No uploaded resources found in state. Run resource-upload apply --path <local file or directory> first.")

        api_base_url = normalize_api_base_url(args.api_base_url)
        client_code = (os.environ.get("ONTOLOGY_STUDIO_CLIENT_CODE") or "").strip()
        if not client_code:
            raise RuntimeError("Missing ONTOLOGY_STUDIO_CLIENT_CODE.")
        headers = {"X-Ontology-Studio-Client-Code": client_code}
        manifest = build_upload_manifest(selected_resources)
        with httpx.Client(timeout=1800.0) as client:
            status_response = client.get(
                f"{api_base_url}/api/v1/ontology-builder/resource-bindings/{ontology_base_id}",
                headers=headers,
            )
            status_response.raise_for_status()
            current_data = unwrap_response(status_response.json())
            if not isinstance(current_data, dict):
                raise RuntimeError("Studio did not return a resource binding status result")
            current_resources = current_data.get("resources") if isinstance(current_data.get("resources"), list) else []
            current_by_path = {
                resource_path(resource): resource
                for resource in current_resources
                if resource_path(resource)
            }
            pre_existing_paths = set(current_by_path)
            bind_manifest = [
                item
                for item in manifest
                if normalize_workspace_path(item.get("workspace_path")) not in current_by_path
                or resource_needs_refresh(current_by_path[normalize_workspace_path(item.get("workspace_path"))], item)
            ]
            if bind_manifest:
                response = client.post(
                    f"{api_base_url}/api/v1/ontology-builder/resources/bind",
                    headers=headers,
                    data={
                        "ontology_base_id": str(ontology_base_id),
                        "manifest_json": json.dumps({"files": bind_manifest}, ensure_ascii=False),
                    },
                )
                response.raise_for_status()
                data = unwrap_response(response.json())
                if not isinstance(data, dict):
                    raise RuntimeError("Studio did not return a resource bind result")
                bound_resources = data.get("resources") if isinstance(data.get("resources"), list) else []
                for resource in bound_resources:
                    path = resource_path(resource)
                    if path:
                        current_by_path[path] = resource
            else:
                data = {
                    "ontology_base_id": str(ontology_base_id),
                    "total": 0,
                    "bound_files": [],
                    "resources": [],
                }

        expected_paths = [normalize_workspace_path(item.get("workspace_path")) for item in manifest]
        refreshed_paths = {
            normalize_workspace_path(item.get("workspace_path"))
            for item in bind_manifest
            if normalize_workspace_path(item.get("workspace_path")) in pre_existing_paths
        }
        newly_bound_paths = {
            normalize_workspace_path(item.get("workspace_path"))
            for item in bind_manifest
            if normalize_workspace_path(item.get("workspace_path")) not in pre_existing_paths
        }
        remaining_missing_paths = [path for path in expected_paths if path and path not in current_by_path]
        if remaining_missing_paths:
            raise RuntimeError(f"Resource binding did not return expected paths: {remaining_missing_paths}")
        resources = [current_by_path[path] for path in expected_paths if path in current_by_path]
        bound_files = [
            {
                **item,
                "status": (
                    "refreshed"
                    if normalize_workspace_path(item.get("workspace_path")) in refreshed_paths
                    else "reused"
                    if normalize_workspace_path(item.get("workspace_path")) in pre_existing_paths
                    else "bound"
                    if normalize_workspace_path(item.get("workspace_path")) in current_by_path
                    else "missing"
                ),
            }
            for item in manifest
        ]

        state_key = str(ontology_base_id)
        state_patch = {
            "resource_bindings": {
                state_key: {
                    "status": "succeeded",
                    "ontology_base_id": state_key,
                    "bound_files": bound_files,
                    "resources": resources,
                    "updated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                }
            }
        }
        current_state = read_state(args.state_file)
        existing_bindings = current_state.get("resource_bindings") if isinstance(current_state.get("resource_bindings"), dict) else {}
        existing_bindings.update(state_patch["resource_bindings"])
        state = write_state(args.state_file, {"resource_bindings": existing_bindings})
        print(
            json.dumps(
                {
                    "ok": True,
                    "result": {
                        "ontology_base_id": str(ontology_base_id),
                        "requested_total": len(manifest),
                        "newly_bound_total": len(newly_bound_paths),
                        "refreshed_total": len(refreshed_paths),
                        "already_bound_total": len(manifest) - len(newly_bound_paths) - len(refreshed_paths),
                        "resource_total": len(resources),
                        "resources": [
                            {
                                "name": resource.get("name"),
                                "type": resource.get("type") or resource.get("resource_type"),
                                "workspace_path": resource_path(resource),
                            }
                            for resource in resources
                        ],
                    },
                    "state_file": args.state_file,
                },
                ensure_ascii=False,
            )
        )
        return 0
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
