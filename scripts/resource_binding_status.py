from __future__ import annotations

import argparse
import json
import os

import httpx

from studio_sync_common import (
    build_upload_manifest,
    latest_selected_resources,
    normalize_api_base_url,
    normalize_workspace_path,
    resolve_ontology_base_id,
    unwrap_response,
)


def resource_path(resource: dict) -> str:
    config = resource.get("config") if isinstance(resource.get("config"), dict) else {}
    return normalize_workspace_path(config.get("path"))


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Fetch currently bound Resource Library entries for an OntologyStudio ontology base. "
            "When local upload state exists, also compare it with the latest selected resources."
        ),
    )
    parser.add_argument("--api-base-url", required=True)
    parser.add_argument("--ontology-base-id", default=None)
    parser.add_argument("--state-file", default="ontology-work/state/studio-sync.json")
    args = parser.parse_args()

    try:
        ontology_base_id = resolve_ontology_base_id(args.ontology_base_id, args.state_file)
        api_base_url = normalize_api_base_url(args.api_base_url)
        client_code = (os.environ.get("ONTOLOGY_STUDIO_CLIENT_CODE") or "").strip()
        if not client_code:
            raise RuntimeError("Missing ONTOLOGY_STUDIO_CLIENT_CODE.")

        with httpx.Client(timeout=60.0) as client:
            response = client.get(
                f"{api_base_url}/api/v1/ontology-builder/resource-bindings/{ontology_base_id}",
                headers={"X-Ontology-Studio-Client-Code": client_code},
            )
        response.raise_for_status()
        data = unwrap_response(response.json())
        if not isinstance(data, dict):
            raise RuntimeError("Studio did not return a resource binding status result")

        remote_resources = data.get("resources") if isinstance(data.get("resources"), list) else []
        remote_by_path = {
            resource_path(resource): resource
            for resource in remote_resources
            if resource_path(resource)
        }
        local_manifest = build_upload_manifest(latest_selected_resources(args.state_file))
        expected = []
        matched = []
        missing = []
        for item in local_manifest:
            path = normalize_workspace_path(item.get("workspace_path"))
            expected_item = {
                "resource_type": item.get("resource_type"),
                "name": item.get("name"),
                "workspace_path": path,
                "upload_relative_path": item.get("upload_relative_path"),
            }
            expected.append(expected_item)
            if path and path in remote_by_path:
                matched.append({**expected_item, "resource": remote_by_path[path]})
            else:
                missing.append(expected_item)

        payload = {
            "ok": True,
            "ontology_base_id": str(ontology_base_id),
            "remote_total": len(remote_resources),
            "remote_resources": remote_resources,
            "local_expected_total": len(expected),
            "matched_total": len(matched),
            "missing_total": len(missing),
            "all_expected_bound": bool(expected) and not missing,
            "matched": matched,
            "missing": missing,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
