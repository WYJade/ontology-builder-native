from __future__ import annotations

from typing import Any

import httpx

from .config import get_builder_api_url

CLIENT_CODE_HEADER = "X-Ontology-Studio-Client-Code"

_RESOURCE_URI_TO_KEY = {
    "ontology-builder://templates/top-ontology/ai-dev-top-ontology-template.json": "top-ontology-template-ai-dev",
    "ontology-builder://templates/business-ontology/business-ontology-json-template.json": "business-ontology-json-template",
    "ontology-builder://examples/neo4j-export-config-example.json": "neo4j-export-config-example",
}


class StudioAPIError(RuntimeError):
    pass


# Backward-compatible name used by server.py error handling.
StudioMCPError = StudioAPIError


def _unwrap_response(payload: dict[str, Any]) -> Any:
    if isinstance(payload, dict) and "data" in payload:
        return payload.get("data")
    return payload


def _require_client_code(client_code: str) -> str:
    code = str(client_code or "").strip()
    if not code:
        raise StudioAPIError("Missing client code. Call builder_set_client_code first.")
    return code


async def _get_json(client_code: str, path: str) -> Any:
    headers = {CLIENT_CODE_HEADER: _require_client_code(client_code)}
    try:
        async with httpx.AsyncClient(base_url=get_builder_api_url(), timeout=60.0) as client:
            response = await client.get(path, headers=headers)
            response.raise_for_status()
            return _unwrap_response(response.json())
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text.strip() if exc.response is not None else str(exc)
        raise StudioAPIError(f"Studio Builder API HTTP {exc.response.status_code}: {detail}") from exc
    except httpx.HTTPError as exc:
        raise StudioAPIError(f"Failed to connect to Studio Builder API: {exc}") from exc
    except Exception as exc:
        raise StudioAPIError(f"Studio Builder API request failed: {exc}") from exc


async def call_studio_tool(client_code: str, tool_name: str, arguments: dict[str, Any] | None = None) -> Any:
    if tool_name != "builder_get_session":
        raise StudioAPIError(f"Unsupported Studio Builder API tool: {tool_name}")
    return await get_studio_session(client_code)


async def get_studio_session(client_code: str) -> dict[str, Any]:
    data = await _get_json(client_code, "/session")
    if not isinstance(data, dict):
        raise StudioAPIError("Studio Builder API returned invalid session payload")
    return data


async def get_studio_prompt_text(
    client_code: str,
    prompt_name: str,
    arguments: dict[str, Any] | None = None,
) -> str:
    _ = arguments
    data = await _get_json(client_code, f"/prompts/{prompt_name}")
    if not isinstance(data, dict) or not isinstance(data.get("content"), str):
        raise StudioAPIError("Studio Builder API returned invalid prompt payload")
    return data["content"]


async def read_studio_resource_text(client_code: str, resource_uri: str) -> str:
    resource_key = _RESOURCE_URI_TO_KEY.get(resource_uri, resource_uri)
    data = await _get_json(client_code, f"/resources/{resource_key}")
    if not isinstance(data, dict) or not isinstance(data.get("content"), str):
        raise StudioAPIError("Studio Builder API returned invalid resource payload")
    return data["content"]
