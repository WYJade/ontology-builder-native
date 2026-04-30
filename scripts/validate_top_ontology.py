#!/usr/bin/env python3
"""Validate top ontology JSON against the OntologyStudio/codex-api save contract."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


TOP_CONTENT_ROOT_KEYS = {"classmate", "relationships"}
TOP_CONTENT_DERIVED_ROOT_KEYS = {
    "classes",
    "relations",
    "relation_rules",
    "class_name_aliases",
    "relation_categories",
    "per_type_allowed_node_properties",
    "per_type_required_node_properties",
}
REQUIRED_CLASS_PROPERTY_KEYS = {"name", "description"}


class ValidationIssue:
    def __init__(self, path: str, message: str, code: str = "TOP_ONTOLOGY_VALIDATION_ERROR") -> None:
        self.path = path
        self.message = message
        self.code = code

    def to_dict(self) -> dict[str, str]:
        return {"code": self.code, "path": self.path, "message": self.message}


def load_json(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError as exc:
        raise SystemExit(f"Top ontology file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid JSON in {path}: {exc}") from exc
    if not isinstance(payload, dict):
        raise SystemExit("Top ontology JSON must be an object.")
    return payload


def require_object(value: Any, path: str, issues: list[ValidationIssue]) -> dict[str, Any] | None:
    if isinstance(value, dict):
        return value
    issues.append(ValidationIssue(path, f"`{path}` must be a JSON object.", "TOP_ONTOLOGY_INVALID_OBJECT"))
    return None


def require_list(value: Any, path: str, issues: list[ValidationIssue]) -> list[Any] | None:
    if isinstance(value, list):
        return value
    issues.append(ValidationIssue(path, f"`{path}` must be a JSON array.", "TOP_ONTOLOGY_INVALID_ARRAY"))
    return None


def require_non_empty_string(value: Any, path: str, issues: list[ValidationIssue]) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    issues.append(ValidationIssue(path, f"`{path}` must be a non-empty string.", "TOP_ONTOLOGY_INVALID_STRING"))
    return None


def validate_property_definitions(
    value: Any,
    path: str,
    issues: list[ValidationIssue],
    *,
    required_property_keys: set[str] | None = None,
) -> None:
    items = require_list(value, path, issues)
    if items is None:
        return

    seen: set[str] = set()
    for index, item in enumerate(items):
        item_path = f"{path}[{index}]"
        item_object = require_object(item, item_path, issues)
        if item_object is None:
            continue
        property_key = require_non_empty_string(
            item_object.get("property_key"),
            f"{item_path}.property_key",
            issues,
        )
        if property_key:
            if property_key in seen:
                issues.append(
                    ValidationIssue(
                        f"{item_path}.property_key",
                        f"`{path}` contains duplicate `property_key`: {property_key}.",
                        "TOP_ONTOLOGY_DUPLICATE_PROPERTY_KEY",
                    )
                )
            seen.add(property_key)
            if property_key == "version_id":
                issues.append(
                    ValidationIssue(
                        f"{item_path}.property_key",
                        "`version_id` must not be declared in top ontology property definitions.",
                        "TOP_ONTOLOGY_RESERVED_PROPERTY_KEY",
                    )
                )
        if not isinstance(item_object.get("required"), bool):
            issues.append(
                ValidationIssue(
                    f"{item_path}.required",
                    f"`{item_path}.required` must be a boolean.",
                    "TOP_ONTOLOGY_INVALID_BOOLEAN",
                )
            )
        note = item_object.get("note")
        if note is not None and not isinstance(note, str):
            issues.append(
                ValidationIssue(
                    f"{item_path}.note",
                    f"`{item_path}.note` must be a string when provided.",
                    "TOP_ONTOLOGY_INVALID_NOTE",
                )
            )

    if required_property_keys:
        missing = sorted(required_property_keys - seen)
        if missing:
            issues.append(
                ValidationIssue(
                    path,
                    f"`{path}` must contain property definitions for: {', '.join(missing)}.",
                    "TOP_ONTOLOGY_MISSING_REQUIRED_PROPERTIES",
                )
            )


def validate_top_ontology(content: dict[str, Any]) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []

    root_keys = set(content)
    missing_root_keys = sorted(TOP_CONTENT_ROOT_KEYS - root_keys)
    if missing_root_keys:
        issues.append(
            ValidationIssue(
                "content_json",
                f"`content_json` is missing required root keys: {', '.join(missing_root_keys)}.",
                "TOP_ONTOLOGY_MISSING_ROOT_KEYS",
            )
        )

    extra_root_keys = sorted(root_keys - TOP_CONTENT_ROOT_KEYS)
    if extra_root_keys:
        derived_root_keys = sorted(set(extra_root_keys) & TOP_CONTENT_DERIVED_ROOT_KEYS)
        if derived_root_keys:
            issues.append(
                ValidationIssue(
                    "content_json",
                    "`content_json` only allows root keys `classmate` and `relationships`; "
                    f"derived root keys are not allowed: {', '.join(derived_root_keys)}.",
                    "TOP_ONTOLOGY_DERIVED_ROOT_KEYS",
                )
            )
        unsupported = sorted(set(extra_root_keys) - set(derived_root_keys))
        if unsupported:
            issues.append(
                ValidationIssue(
                    "content_json",
                    "`content_json` only allows root keys `classmate` and `relationships`; "
                    f"unsupported root keys: {', '.join(unsupported)}.",
                    "TOP_ONTOLOGY_UNSUPPORTED_ROOT_KEYS",
                )
            )

    classmate = require_list(content.get("classmate"), "content_json.classmate", issues) or []
    relationships = require_list(content.get("relationships"), "content_json.relationships", issues) or []

    class_ids: set[str] = set()
    for index, class_item in enumerate(classmate):
        class_path = f"content_json.classmate[{index}]"
        class_object = require_object(class_item, class_path, issues)
        if class_object is None:
            continue
        class_id = require_non_empty_string(class_object.get("id"), f"{class_path}.id", issues)
        if class_id:
            if class_id in class_ids:
                issues.append(
                    ValidationIssue(
                        f"{class_path}.id",
                        f"`content_json.classmate` contains duplicate class id: {class_id}.",
                        "TOP_ONTOLOGY_DUPLICATE_CLASS_ID",
                    )
                )
            class_ids.add(class_id)
        require_non_empty_string(class_object.get("name"), f"{class_path}.name", issues)
        require_non_empty_string(class_object.get("description"), f"{class_path}.description", issues)
        validate_property_definitions(
            class_object.get("business_ontology_properties_list"),
            f"{class_path}.business_ontology_properties_list",
            issues,
            required_property_keys=REQUIRED_CLASS_PROPERTY_KEYS,
        )

    for index, relation_item in enumerate(relationships):
        relation_path = f"content_json.relationships[{index}]"
        relation_object = require_object(relation_item, relation_path, issues)
        if relation_object is None:
            continue
        if "type" in relation_object:
            issues.append(
                ValidationIssue(
                    f"{relation_path}.type",
                    "Top ontology relationships must use `relationtype` as a list; do not persist a single `type` field.",
                    "TOP_ONTOLOGY_UNSUPPORTED_RELATION_FORMAT",
                )
            )
        if "relation_name" in relation_object:
            issues.append(
                ValidationIssue(
                    f"{relation_path}.relation_name",
                    "Top ontology relationships must not store `relation_name` directly.",
                    "TOP_ONTOLOGY_UNSUPPORTED_RELATION_FORMAT",
                )
            )

        source = require_non_empty_string(relation_object.get("source"), f"{relation_path}.source", issues)
        target = require_non_empty_string(relation_object.get("target"), f"{relation_path}.target", issues)
        if source and source not in class_ids:
            issues.append(
                ValidationIssue(
                    f"{relation_path}.source",
                    f"`{relation_path}.source` references unknown class id: {source}.",
                    "TOP_ONTOLOGY_UNKNOWN_RELATION_SOURCE",
                )
            )
        if target and target not in class_ids:
            issues.append(
                ValidationIssue(
                    f"{relation_path}.target",
                    f"`{relation_path}.target` references unknown class id: {target}.",
                    "TOP_ONTOLOGY_UNKNOWN_RELATION_TARGET",
                )
            )

        relation_types = require_list(relation_object.get("relationtype"), f"{relation_path}.relationtype", issues)
        if relation_types is not None:
            normalized_relation_types: list[str] = []
            for type_index, relation_type in enumerate(relation_types):
                normalized = require_non_empty_string(
                    relation_type,
                    f"{relation_path}.relationtype[{type_index}]",
                    issues,
                )
                if normalized:
                    normalized_relation_types.append(normalized)
            if not normalized_relation_types:
                issues.append(
                    ValidationIssue(
                        f"{relation_path}.relationtype",
                        f"`{relation_path}.relationtype` must not be empty.",
                        "TOP_ONTOLOGY_EMPTY_RELATIONTYPE",
                    )
                )
            if len(set(normalized_relation_types)) != len(normalized_relation_types):
                issues.append(
                    ValidationIssue(
                        f"{relation_path}.relationtype",
                        f"`{relation_path}.relationtype` must not contain duplicates.",
                        "TOP_ONTOLOGY_DUPLICATE_RELATIONTYPE",
                    )
                )

        require_non_empty_string(relation_object.get("description"), f"{relation_path}.description", issues)
        validate_property_definitions(
            relation_object.get("business_ontology_relationship_properties_list"),
            f"{relation_path}.business_ontology_relationship_properties_list",
            issues,
        )

    return issues


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate top ontology JSON against the OntologyStudio/codex-api save contract."
    )
    parser.add_argument("--top", required=True, help="Path to top ontology JSON.")
    parser.add_argument("--report-json", help="Optional path to write validation report JSON.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    top_path = Path(args.top)
    content = load_json(top_path)
    issues = validate_top_ontology(content)
    payload = {
        "ok": not issues,
        "top_ontology_path": str(top_path.as_posix()),
        "rule_source": "OntologyStudio/codex-api top ontology content_json save contract",
        "errors": [issue.to_dict() for issue in issues],
    }
    if args.report_json:
        report_path = Path(args.report_json)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
