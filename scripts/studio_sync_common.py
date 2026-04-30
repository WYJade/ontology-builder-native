from __future__ import annotations

import hashlib
import json
import mimetypes
from pathlib import Path
from typing import Any

def normalize_api_base_url(value: str) -> str:
    text = str(value or "").strip().rstrip("/")
    if not text:
        raise ValueError("api base url is required")
    return text


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def file_info(path: Path, *, include_hash: bool = True) -> dict[str, Any]:
    resolved = path.expanduser().resolve()
    stat = resolved.stat()
    return {
        "path": str(resolved),
        "name": resolved.name,
        "size": stat.st_size,
        "sha256": sha256_file(resolved) if include_hash else None,
        "mime_type": mimetypes.guess_type(resolved.name)[0] or "application/octet-stream",
    }



def read_state(state_file: str | None) -> dict[str, Any]:
    path = Path(state_file or "ontology-work/state/studio-sync.json")
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def write_state(state_file: str | None, patch: dict[str, Any]) -> dict[str, Any]:
    path = Path(state_file or "ontology-work/state/studio-sync.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    state = read_state(str(path))
    state.update(patch)
    path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return state


def unwrap_response(payload: dict[str, Any]) -> Any:
    if isinstance(payload, dict) and "data" in payload:
        return payload.get("data")
    return payload
