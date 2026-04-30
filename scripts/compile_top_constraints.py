#!/usr/bin/env python3
"""Compile top ontology JSON into a compact validation contract."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def load_json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError as exc:
        raise SystemExit(f"Top ontology file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid JSON in {path}: {exc}") from exc


def ensure_list(value: Any, field_name: str) -> list[Any]:
    if not isinstance(value, list):
        raise SystemExit(f"Expected '{field_name}' to be a list.")
    return value


def ensure_object(value: Any, field_name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise SystemExit(f"Expected '{field_name}' to be an object.")
    return value


def normalize_top_ontology(top_ontology: dict[str, Any]) -> dict[str, Any]:
    if isinstance(top_ontology.get("classmate"), list):
        return normalize_classmate_top_ontology(top_ontology)
    if isinstance(top_ontology.get("classes"), list):
        return top_ontology
    raise SystemExit("Expected canonical 'classmate' or legacy 'classes' to be a list.")


def normalize_classmate_top_ontology(top_ontology: dict[str, Any]) -> dict[str, Any]:
    classes = []
    class_extra_property_schema: dict[str, dict[str, list[str]]] = {}
    class_name_aliases: dict[str, list[str]] = {}
    legacy_name_by_alias: dict[str, str] = {}
    required_node_properties: set[str] = set()
    per_type_required_node_properties: dict[str, list[str]] = {}
    per_type_allowed_node_properties: dict[str, list[str]] = {}
    relation_categories: list[dict[str, str]] = []
    relation_category_names: set[str] = set()
    relations: list[dict[str, str]] = []
    relation_rules: dict[str, dict[str, Any]] = {}

    for item in ensure_list(top_ontology.get("classmate"), "classmate"):
        class_id = item.get("id")
        class_name = item.get("name")
        class_description = item.get("description", "")
        if not isinstance(class_name, str) or not class_name.strip():
            raise SystemExit("Each classmate item requires a non-empty string 'name'.")
        canonical_name = class_name.strip()
        aliases = [canonical_name]
        if isinstance(class_id, str) and class_id.strip() and class_id.strip() != canonical_name:
            aliases.append(class_id.strip())
        classes.append(
            {
                "name": canonical_name,
                "description": class_description,
            }
        )
        class_name_aliases[canonical_name] = aliases
        for alias in aliases:
            legacy_name_by_alias[alias] = canonical_name

        optional_keys: list[str] = []
        required_keys: list[str] = []
        for prop in ensure_list(
            item.get("business_ontology_properties_list", []),
            f"classmate.{canonical_name}.business_ontology_properties_list",
        ):
            key = prop.get("property_key")
            if not isinstance(key, str) or not key.strip():
                raise SystemExit(
                    f"classmate.{canonical_name}.business_ontology_properties_list requires property_key."
                )
            if bool(prop.get("required", False)):
                required_keys.append(key)
            else:
                optional_keys.append(key)
            required_node_properties.add(key)
        class_extra_property_schema[canonical_name] = {"optional_keys": optional_keys}
        per_type_required_node_properties[canonical_name] = sorted(set(required_keys))
        per_type_allowed_node_properties[canonical_name] = sorted(
            set(required_keys + optional_keys)
        )

    for relation in ensure_list(top_ontology.get("relationships", []), "relationships"):
        source = relation.get("source")
        target = relation.get("target")
        if not isinstance(source, str) or not source.strip():
            raise SystemExit("Each relationship requires a non-empty string 'source'.")
        if not isinstance(target, str) or not target.strip():
            raise SystemExit("Each relationship requires a non-empty string 'target'.")
        source_name = legacy_name_by_alias.get(source.strip())
        target_name = legacy_name_by_alias.get(target.strip())
        if not source_name:
            raise SystemExit(f"Relationship source '{source}' is not declared in classmate[].id or classmate[].name.")
        if not target_name:
            raise SystemExit(f"Relationship target '{target}' is not declared in classmate[].id or classmate[].name.")
        relation_types = ensure_list(
            relation.get("relationtype", []),
            f"relationships.{source_name}->{target_name}.relationtype",
        )
        for relation_type in relation_types:
            if not isinstance(relation_type, str) or not relation_type.strip():
                raise SystemExit(
                    f"relationships.{source_name}->{target_name}.relationtype contains an empty value."
                )
            if relation_type not in relation_category_names:
                relation_category_names.add(relation_type)
                relation_categories.append(
                    {"name": relation_type, "description": relation.get("description", "")}
                )
            relations.append(
                {
                    "source": source_name,
                    "target": target_name,
                    "type": relation_type,
                }
            )
            required_relation_keys: list[str] = []
            allowed_relation_keys: list[str] = []
            for prop in ensure_list(
                relation.get("business_ontology_relationship_properties_list", []),
                f"relationships.{source_name}->{target_name}.business_ontology_relationship_properties_list",
            ):
                key = prop.get("property_key")
                if not isinstance(key, str) or not key.strip():
                    raise SystemExit(
                        "Relationship property definition requires non-empty 'property_key'."
                    )
                allowed_relation_keys.append(key)
                if bool(prop.get("required", False)):
                    required_relation_keys.append(key)
            relation_rules[f"{source_name}|{relation_type}|{target_name}"] = {
                "source_type": source_name,
                "relation_type": relation_type,
                "target_type": target_name,
                "required_properties": sorted(set(required_relation_keys)),
                "allowed_properties": sorted(set(allowed_relation_keys)),
            }

    return {
        "meta": top_ontology.get("meta", {}),
        "classes": classes,
        "relation_categories": relation_categories,
        "relations": relations,
        "instance_property_schema": {
            "required_keys": sorted(required_node_properties),
        },
        "common_optional_metadata_keys": ensure_list(
            top_ontology.get("common_optional_metadata_keys", []),
            "common_optional_metadata_keys",
        ),
        "class_extra_property_schema": class_extra_property_schema,
        "per_type_required_node_properties": per_type_required_node_properties,
        "per_type_allowed_node_properties": per_type_allowed_node_properties,
        "relation_rules": relation_rules,
        "class_name_aliases": class_name_aliases,
        "stability_contract": top_ontology.get("stability_contract", {}),
        "relation_category_policy": top_ontology.get("relation_category_policy", {}),
    }


def compile_constraints(top_ontology: dict[str, Any], source_path: Path) -> dict[str, Any]:
    top_ontology = normalize_top_ontology(top_ontology)
    classes = ensure_list(top_ontology.get("classes"), "classes")
    relation_categories = ensure_list(
        top_ontology.get("relation_categories"), "relation_categories"
    )
    relations = ensure_list(top_ontology.get("relations"), "relations")

    class_names: set[str] = set()
    for item in classes:
        class_name = item.get("name")
        if not isinstance(class_name, str) or not class_name.strip():
            raise SystemExit("Each class requires a non-empty string 'name'.")
        canonical_name = class_name.strip()
        if canonical_name in class_names:
            raise SystemExit(f"Duplicate class name detected: {canonical_name}")
        class_names.add(canonical_name)

    relation_type_names: set[str] = set()
    for item in relation_categories:
        name = item.get("name")
        if not isinstance(name, str) or not name.strip():
            raise SystemExit("Each relation category requires a non-empty string 'name'.")
        relation_type_names.add(name)

    allowed_directions: list[dict[str, str]] = []
    allowed_direction_keys: list[str] = []
    for relation in relations:
        source = relation.get("source")
        relation_type = relation.get("type")
        target = relation.get("target")
        if source not in class_names:
            raise SystemExit(f"Relation source '{source}' is not declared in classes[].name.")
        if target not in class_names:
            raise SystemExit(f"Relation target '{target}' is not declared in classes[].name.")
        if relation_type not in relation_type_names:
            raise SystemExit(
                f"Relation type '{relation_type}' is not declared in relation_categories[].name."
            )
        direction = {
            "source_type": source,
            "relation_type": relation_type,
            "target_type": target,
        }
        allowed_directions.append(direction)
        allowed_direction_keys.append(f"{source}|{relation_type}|{target}")

    required_node_properties = ensure_list(
        top_ontology.get("instance_property_schema", {}).get("required_keys", []),
        "instance_property_schema.required_keys",
    )
    common_optional_properties = ensure_list(
        top_ontology.get("common_optional_metadata_keys", []),
        "common_optional_metadata_keys",
    )

    per_type_optional_properties: dict[str, list[str]] = {}
    per_type_required_properties: dict[str, list[str]] = {}
    per_type_allowed_properties: dict[str, list[str]] = {}
    class_extra_property_schema = top_ontology.get("class_extra_property_schema", {})
    if class_extra_property_schema and not isinstance(class_extra_property_schema, dict):
        raise SystemExit("Expected 'class_extra_property_schema' to be an object.")
    for class_name, schema in class_extra_property_schema.items():
        optional_keys = ensure_list(
            schema.get("optional_keys", []),
            f"class_extra_property_schema.{class_name}.optional_keys",
        )
        per_type_optional_properties[class_name] = sorted(
            str(item) for item in optional_keys
        )
    per_type_required_node_properties = ensure_object(
        top_ontology.get("per_type_required_node_properties", {}),
        "per_type_required_node_properties",
    )
    for class_name, keys in per_type_required_node_properties.items():
        per_type_required_properties[class_name] = sorted(
            str(item)
            for item in ensure_list(keys, f"per_type_required_node_properties.{class_name}")
        )
    per_type_allowed_node_properties = ensure_object(
        top_ontology.get("per_type_allowed_node_properties", {}),
        "per_type_allowed_node_properties",
    )
    for class_name, keys in per_type_allowed_node_properties.items():
        per_type_allowed_properties[class_name] = sorted(
            str(item)
            for item in ensure_list(keys, f"per_type_allowed_node_properties.{class_name}")
        )
    relation_rules = ensure_object(top_ontology.get("relation_rules", {}), "relation_rules")
    compiled_relation_rules: dict[str, dict[str, Any]] = {}
    for key, rule in relation_rules.items():
        if not isinstance(rule, dict):
            raise SystemExit(f"Expected relation_rules.{key} to be an object.")
        source_type = rule.get("source_type")
        relation_type = rule.get("relation_type")
        target_type = rule.get("target_type")
        if source_type not in class_names or target_type not in class_names:
            raise SystemExit(f"Relation rule '{key}' references undeclared class names.")
        if relation_type not in relation_type_names:
            raise SystemExit(f"Relation rule '{key}' references undeclared relation type.")
        compiled_relation_rules[str(key)] = {
            "source_type": str(source_type),
            "relation_type": str(relation_type),
            "target_type": str(target_type),
            "required_properties": [
                str(item)
                for item in ensure_list(rule.get("required_properties", []), f"{key}.required")
            ],
            "allowed_properties": [
                str(item)
                for item in ensure_list(rule.get("allowed_properties", []), f"{key}.allowed")
            ],
        }

    stability_contract = top_ontology.get("stability_contract", {})
    relation_category_policy = top_ontology.get("relation_category_policy", {})
    forbidden_node_markers = [
        "TopObject",
        "TopProcess",
        "TopCompetency",
        "TopOntologyClass",
        "TopRelationCategory",
        "RelationCategory",
    ]

    compiler_path = Path(__file__).resolve()
    timestamp = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    class_name_aliases = ensure_object(
        top_ontology.get("class_name_aliases", {}),
        "class_name_aliases",
    )

    return {
        "meta": {
            "compiled_at": timestamp,
            "source_top_ontology_path": str(source_path.as_posix()),
            "source_ontology_name": top_ontology.get("meta", {}).get("ontology_name"),
            "source_version": top_ontology.get("meta", {}).get("version"),
            "compiler_script": str(compiler_path.as_posix()),
        },
        "constraints": {
            "allowed_node_types": sorted(class_names),
            "top_class_names": sorted(class_names),
            "class_name_aliases": {
                key: sorted(str(alias) for alias in ensure_list(value, f"class_name_aliases.{key}"))
                for key, value in sorted(class_name_aliases.items())
            },
            "allowed_relation_types": sorted(relation_type_names),
            "allowed_relation_directions": allowed_directions,
            "allowed_relation_direction_keys": sorted(allowed_direction_keys),
            "required_node_properties": [str(item) for item in required_node_properties],
            "common_optional_node_properties": [
                str(item) for item in common_optional_properties
            ],
            "per_type_optional_node_properties": per_type_optional_properties,
            "per_type_required_node_properties": per_type_required_properties,
            "per_type_allowed_node_properties": per_type_allowed_properties,
            "relation_rules": compiled_relation_rules,
            "neo4j_guards": {
                "top_nodes_allowed": False,
                "top_to_business_edges_allowed": bool(
                    stability_contract.get("allow_top_to_business_edges_in_neo4j", False)
                ),
                "relation_category_nodes_allowed": bool(
                    relation_category_policy.get("persist_as_nodes", False)
                ),
                "forbidden_node_markers": forbidden_node_markers,
            },
            "validation_checks": [
                "allowed_node_types",
                "allowed_relation_types",
                "allowed_relation_directions",
                "required_node_properties",
                "edge_endpoint_integrity",
                "duplicate_business_edge_key",
                "no_top_nodes_in_business_graph",
                "no_top_to_business_edges",
            ],
        },
    }


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compile top ontology JSON into a compact constraint contract."
    )
    parser.add_argument("--top", required=True, help="Path to top ontology JSON.")
    parser.add_argument("--out", required=True, help="Path to compiled constraints JSON.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    top_path = Path(args.top).resolve()
    out_path = Path(args.out).resolve()
    top_ontology = load_json(top_path)
    compiled = compile_constraints(top_ontology, top_path)
    write_json(out_path, compiled)
    print(f"Compiled constraints written to: {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
