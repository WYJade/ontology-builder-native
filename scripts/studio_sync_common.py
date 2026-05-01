from __future__ import annotations

import hashlib
import json
import mimetypes
import re
import sys
from pathlib import Path
from typing import Any


def reject_client_code_argv(argv: list[str] | None = None) -> None:
    values = sys.argv[1:] if argv is None else argv
    if any(item == "--client-code" or item.startswith("--client-code=") for item in values):
        print(
            "error: --client-code is not supported. Set ONTOLOGY_STUDIO_CLIENT_CODE in the command environment.",
            file=sys.stderr,
        )
        raise SystemExit(2)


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


_SOURCE_LABEL_UNSAFE_RE = re.compile(r"[^\w.\-\u4e00-\u9fff]+", re.UNICODE)
_SKIP_DIRS = {".git", ".venv", "__pycache__", ".converted"}
_SKIP_FILES = {".DS_Store"}


def resolve_ontology_base_id(explicit: str | None, state_file: str | None) -> str:
    if explicit and str(explicit).strip():
        return str(explicit).strip()
    state = read_state(state_file)
    ontology_base_id = str(state.get("ontology_base_id") or "").strip()
    if not ontology_base_id:
        raise ValueError("ontology_base_id is required or must exist in studio sync state")
    return ontology_base_id


def safe_source_label(path: Path) -> str:
    stem = path.stem if path.is_file() else path.name
    text = _SOURCE_LABEL_UNSAFE_RE.sub("_", str(stem or "source")).strip("._-")
    return text[:80] or "source"


def short_path_hash(path: Path) -> str:
    return hashlib.sha256(str(path.expanduser().resolve()).encode("utf-8")).hexdigest()[:8]


def _safe_relative_parts(relative_path: Path) -> list[str]:
    parts: list[str] = []
    for part in relative_path.parts:
        text = str(part or "").strip()
        if text in {"", ".", ".."}:
            continue
        text = text.replace("/", "_").replace("\\", "_")
        if text:
            parts.append(text)
    return parts


def collect_resource_files(paths: list[str], *, workdir: str | None = None) -> list[dict[str, Any]]:
    workdir_path = Path(workdir or ".").expanduser().resolve()
    collected: list[dict[str, Any]] = []
    seen_upload_paths: set[str] = set()

    def add_file(file_path: Path, selected_root: Path, *, source_kind: str) -> None:
        resolved_file = file_path.expanduser().resolve()
        if not resolved_file.is_file() or resolved_file.name in _SKIP_FILES:
            return

        try:
            relative_to_workdir = resolved_file.relative_to(workdir_path)
            upload_relative_path = Path(*_safe_relative_parts(relative_to_workdir)).as_posix()
            source = "workdir"
        except ValueError:
            label = safe_source_label(selected_root)
            source_hash = short_path_hash(selected_root)
            if selected_root.is_dir():
                inside_source = resolved_file.relative_to(selected_root.expanduser().resolve())
            else:
                inside_source = Path(resolved_file.name)
            upload_relative_path = (
                Path("_external")
                / f"{label}-{source_hash}"
                / Path(*_safe_relative_parts(inside_source))
            ).as_posix()
            source = "external"

        if not upload_relative_path:
            return
        if upload_relative_path in seen_upload_paths:
            raise ValueError(f"Duplicate upload target path: {upload_relative_path}")
        seen_upload_paths.add(upload_relative_path)

        info = file_info(resolved_file, include_hash=True)
        info.pop("path", None)
        collected.append(
            {
                **info,
                "local_path": str(resolved_file),
                "upload_relative_path": upload_relative_path,
                "source_kind": source_kind if source == "external" else "workdir",
                "source": source,
            }
        )

    for raw_path in paths:
        candidate = Path(str(raw_path or "").strip()).expanduser()
        resolved = candidate.resolve()
        if not resolved.exists():
            raise ValueError(f"Resource path not found: {raw_path}")
        if resolved.is_file():
            add_file(resolved, resolved, source_kind="external_file")
        elif resolved.is_dir():
            for child in sorted(resolved.rglob("*")):
                if any(part in _SKIP_DIRS for part in child.parts):
                    continue
                add_file(child, resolved, source_kind="external_directory")
        else:
            raise ValueError(f"Unsupported resource path: {raw_path}")

    return collected


def build_upload_manifest(files: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "upload_relative_path": item["upload_relative_path"],
            "name": item["name"],
            "size": item["size"],
            "sha256": item["sha256"],
            "source_kind": item.get("source_kind"),
            **({"workspace_path": item["workspace_path"]} if item.get("workspace_path") else {}),
        }
        for item in files
    ]


def latest_uploaded_files(state_file: str | None) -> list[dict[str, Any]]:
    state = read_state(state_file)
    upload = state.get("resource_upload")
    if not isinstance(upload, dict):
        return []
    files = upload.get("uploaded_files")
    return files if isinstance(files, list) else []
