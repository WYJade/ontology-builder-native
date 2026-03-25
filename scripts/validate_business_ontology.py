#!/usr/bin/env python3
"""Validate business ontology data against top ontology rules."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from compile_top_constraints import compile_constraints, load_json as load_top_json


@dataclass
class ValidationMessage:
    code: str
    message: str


def load_json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise SystemExit(f"JSON file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid JSON in {path}: {exc}") from exc


def ensure_object(value: Any, name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise SystemExit(f"Expected '{name}' to be an object.")
    return value


def ensure_list(value: Any, name: str) -> list[Any]:
    if not isinstance(value, list):
        raise SystemExit(f"Expected '{name}' to be a list.")
    return value


def extract_graph(payload: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if isinstance(payload.get("ontology"), dict):
        ontology = ensure_object(payload["ontology"], "ontology")
        business = ensure_object(ontology.get("business", {}), "ontology.business")
        nodes = business.get("nodes", [])
        edges = business.get("edges", business.get("relationships", []))
        return ensure_list(nodes, "ontology.business.nodes"), ensure_list(
            edges, "ontology.business.edges"
        )
    if isinstance(payload.get("graph"), dict):
        graph = ensure_object(payload["graph"], "graph")
        nodes = graph.get("nodes", [])
        edges = graph.get("edges", graph.get("relationships", []))
    else:
        nodes = payload.get("nodes", [])
        edges = payload.get("edges", payload.get("relationships", []))
    return ensure_list(nodes, "nodes"), ensure_list(edges, "edges")


def normalize_properties(item: dict[str, Any]) -> dict[str, Any]:
    properties = item.get("properties", {})
    if properties is None:
        properties = {}
    if not isinstance(properties, dict):
        properties = {}
    merged = dict(properties)
    for key, value in item.items():
        if key in {"id", "type", "labels", "node_type", "properties", "from", "to", "start", "end", "description"}:
            continue
        merged.setdefault(key, value)
    return merged


def node_identifier(node: dict[str, Any]) -> str | None:
    node_id = node.get("id")
    if isinstance(node_id, str) and node_id.strip():
        return node_id.strip()
    properties = node.get("properties", {})
    if isinstance(properties, dict):
        for key in ("uuid", "id", "name"):
            value = properties.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return None


def edge_identifier(edge: dict[str, Any]) -> str:
    edge_id = edge.get("id")
    if isinstance(edge_id, str) and edge_id.strip():
        return edge_id.strip()
    edge_uuid = edge.get("uuid")
    if isinstance(edge_uuid, str) and edge_uuid.strip():
        return edge_uuid.strip()
    properties = edge.get("properties", {})
    if isinstance(properties, dict):
        for key in ("uuid", "id"):
            value = properties.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return "<missing-edge-id>"


def resolve_endpoint_ref(endpoint: Any) -> str | None:
    if isinstance(endpoint, str) and endpoint.strip():
        return endpoint.strip()
    if isinstance(endpoint, dict):
        properties = endpoint.get("properties", {})
        if isinstance(properties, dict):
            for key in ("uuid", "id", "name"):
                value = properties.get(key)
                if isinstance(value, str) and value.strip():
                    return value.strip()
        for key in ("uuid", "id", "name"):
            value = endpoint.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return None


def resolve_node_type(
    node: dict[str, Any],
    allowed_types: set[str],
    aliases_to_name: dict[str, str],
) -> str | None:
    node_type = node.get("type")
    if isinstance(node_type, str):
        if node_type in aliases_to_name:
            return aliases_to_name[node_type]
        if node_type in allowed_types:
            return node_type

    labels = node.get("labels")
    if isinstance(labels, list):
        for label in labels:
            if label in aliases_to_name:
                return aliases_to_name[label]
            if label in allowed_types:
                return label

    node_type = node.get("node_type")
    if isinstance(node_type, str):
        if node_type in aliases_to_name:
            return aliases_to_name[node_type]
        if node_type in allowed_types:
            return node_type
    return None


def extract_relation_name(edge: dict[str, Any]) -> str:
    if isinstance(edge.get("relation_name"), str):
        return edge["relation_name"].strip()
    properties = edge.get("properties", {})
    if isinstance(properties, dict):
        value = properties.get("relation_name")
        if isinstance(value, str):
            return value.strip()
    return ""


def evaluate_schema_contamination(
    payload: dict[str, Any],
    nodes: list[dict[str, Any]],
    forbidden_markers: set[str],
) -> list[ValidationMessage]:
    errors: list[ValidationMessage] = []

    diagnostics = payload.get("snapshot_diagnostics", {})
    if isinstance(diagnostics, dict):
        top_nodes = int(diagnostics.get("top_nodes_detected", 0) or 0)
        top_edges = int(diagnostics.get("top_to_business_edges_detected", 0) or 0)
        relation_nodes = int(diagnostics.get("relation_category_nodes_detected", 0) or 0)
        if top_nodes > 0:
            errors.append(
                ValidationMessage(
                    "top_nodes_detected",
                    f"Snapshot diagnostics reported {top_nodes} top ontology nodes in business graph.",
                )
            )
        if top_edges > 0:
            errors.append(
                ValidationMessage(
                    "top_to_business_edges_detected",
                    f"Snapshot diagnostics reported {top_edges} top-to-business edges in business graph.",
                )
            )
        if relation_nodes > 0:
            errors.append(
                ValidationMessage(
                    "relation_category_nodes_detected",
                    f"Snapshot diagnostics reported {relation_nodes} relation category nodes in business graph.",
                )
            )

    for node in nodes:
        labels = node.get("labels", [])
        if isinstance(labels, list) and any(label in forbidden_markers for label in labels):
            errors.append(
                ValidationMessage(
                    "forbidden_schema_label",
                    f"Node '{node.get('id')}' contains forbidden schema label(s): {labels}",
                )
            )
        properties = normalize_properties(node)
        ontology_level = properties.get("ontology_level")
        node_role = properties.get("node_role")
        if ontology_level in {"top", "schema"} or node_role in {
            "top",
            "top_class",
            "relation_category",
            "schema",
        }:
            errors.append(
                ValidationMessage(
                    "schema_node_role",
                    f"Node '{node.get('id')}' is marked as schema/top and cannot appear in business graph.",
                )
            )
    return errors


def validate_business_graph(
    constraints_payload: dict[str, Any],
    business_payload: dict[str, Any],
    source_path: Path,
    process_name: str | None,
) -> dict[str, Any]:
    constraints = ensure_object(constraints_payload.get("constraints"), "constraints")
    nodes, edges = extract_graph(business_payload)

    allowed_types = set(ensure_list(constraints.get("allowed_node_types", []), "allowed_node_types"))
    aliases_to_name: dict[str, str] = {}
    for class_name in allowed_types:
        aliases_to_name[str(class_name)] = str(class_name)
    for class_name, aliases in ensure_object(
        constraints.get("class_name_aliases", {}),
        "class_name_aliases",
    ).items():
        aliases_to_name[str(class_name)] = str(class_name)
        for alias in ensure_list(aliases, f"class_name_aliases.{class_name}"):
            aliases_to_name[str(alias)] = str(class_name)
    allowed_edge_types = set(
        ensure_list(constraints.get("allowed_relation_types", []), "allowed_relation_types")
    )
    allowed_direction_keys = set(
        ensure_list(
            constraints.get("allowed_relation_direction_keys", []),
            "allowed_relation_direction_keys",
        )
    )
    per_type_required_node_properties = ensure_object(
        constraints.get("per_type_required_node_properties", {}),
        "per_type_required_node_properties",
    )
    per_type_allowed_node_properties = ensure_object(
        constraints.get("per_type_allowed_node_properties", {}),
        "per_type_allowed_node_properties",
    )
    relation_rules = ensure_object(constraints.get("relation_rules", {}), "relation_rules")
    forbidden_markers = set(
        ensure_list(
            constraints.get("neo4j_guards", {}).get("forbidden_node_markers", []),
            "neo4j_guards.forbidden_node_markers",
        )
    )

    errors: list[ValidationMessage] = []
    warnings: list[ValidationMessage] = []
    checks: dict[str, str] = {}

    node_index: dict[str, str] = {}
    duplicate_node_ids = [
        item
        for item, count in Counter(node_identifier(node) for node in nodes if node_identifier(node)).items()
        if count > 1
    ]
    if duplicate_node_ids:
        for node_id in duplicate_node_ids:
            errors.append(
                ValidationMessage(
                    "duplicate_node_id",
                    f"Duplicate node id detected: {node_id}",
                )
            )
        checks["node_id_uniqueness"] = "fail"
    else:
        checks["node_id_uniqueness"] = "pass"

    node_type_errors = 0
    node_property_errors = 0
    unexpected_node_property_errors = 0
    for node in nodes:
        node_id = node_identifier(node)
        if not isinstance(node_id, str) or not node_id.strip():
            errors.append(
                ValidationMessage(
                    "missing_node_id",
                    "A business node is missing a stable identifier (id/uuid/name).",
                )
            )
            continue
        resolved_type = resolve_node_type(node, allowed_types, aliases_to_name)
        if not resolved_type:
            node_type_errors += 1
            errors.append(
                ValidationMessage(
                    "invalid_node_type",
                    f"Node '{node_id}' uses a type/label that is not defined in compiled top constraints.",
                )
            )
            continue
        node_index[node_id] = resolved_type
        properties = normalize_properties(node)
        required_node_properties = ensure_list(
            per_type_required_node_properties.get(resolved_type, []),
            f"per_type_required_node_properties.{resolved_type}",
        )
        allowed_node_properties = set(
            ensure_list(
                per_type_allowed_node_properties.get(resolved_type, []),
                f"per_type_allowed_node_properties.{resolved_type}",
            )
        )
        missing_properties = [
            key
            for key in required_node_properties
            if key not in properties or properties.get(key) in (None, "")
        ]
        if missing_properties:
            node_property_errors += 1
            errors.append(
                ValidationMessage(
                    "missing_required_node_properties",
                    f"Node '{node_id}' is missing required properties: {', '.join(missing_properties)}",
                )
            )
        unexpected_properties = sorted(key for key in properties if key not in allowed_node_properties)
        if unexpected_properties:
            unexpected_node_property_errors += 1
            errors.append(
                ValidationMessage(
                    "unexpected_node_properties",
                    f"Node '{node_id}' contains unexpected properties: {', '.join(unexpected_properties)}",
                )
            )

    checks["allowed_node_types"] = "pass" if node_type_errors == 0 else "fail"
    checks["required_node_properties"] = "pass" if node_property_errors == 0 else "fail"
    checks["allowed_node_properties"] = (
        "pass" if unexpected_node_property_errors == 0 else "fail"
    )

    endpoint_errors = 0
    edge_type_errors = 0
    edge_direction_errors = 0
    edge_property_errors = 0
    edge_keys: Counter[tuple[str, str, str, str]] = Counter()
    for edge in edges:
        from_id = resolve_endpoint_ref(edge.get("from", edge.get("start")))
        to_id = resolve_endpoint_ref(edge.get("to", edge.get("end")))
        edge_type = edge.get("type")
        edge_id = edge_identifier(edge)
        if from_id not in node_index or to_id not in node_index:
            endpoint_errors += 1
            errors.append(
                ValidationMessage(
                    "invalid_edge_endpoint",
                    f"Edge '{edge_id}' references missing endpoint(s): from={from_id}, to={to_id}",
                )
            )
            continue
        if edge_type not in allowed_edge_types:
            edge_type_errors += 1
            errors.append(
                ValidationMessage(
                    "invalid_edge_type",
                    f"Edge '{edge_id}' uses relation type '{edge_type}' which is not allowed.",
                )
            )
            continue
        direction_key = f"{node_index[from_id]}|{edge_type}|{node_index[to_id]}"
        if direction_key not in allowed_direction_keys:
            edge_direction_errors += 1
            errors.append(
                ValidationMessage(
                    "invalid_edge_direction",
                    f"Edge '{edge_id}' violates top ontology direction: {direction_key}",
                )
            )
            continue
        relation_rule = ensure_object(relation_rules.get(direction_key, {}), f"relation_rules.{direction_key}")
        required_relation_properties = ensure_list(
            relation_rule.get("required_properties", []),
            f"relation_rules.{direction_key}.required_properties",
        )
        allowed_relation_properties = set(
            ensure_list(
                relation_rule.get("allowed_properties", []),
                f"relation_rules.{direction_key}.allowed_properties",
            )
        )
        relation_name = extract_relation_name(edge)
        edge_keys[(str(from_id), str(to_id), str(edge_type), relation_name)] += 1
        edge_properties = normalize_properties(edge)
        missing_relation_properties = [
            key
            for key in required_relation_properties
            if key not in edge_properties or edge_properties.get(key) in (None, "")
        ]
        if missing_relation_properties:
            edge_property_errors += 1
            errors.append(
                ValidationMessage(
                    "missing_required_relationship_properties",
                    "Edge "
                    f"'{edge_id}' is missing required relationship properties: "
                    f"{', '.join(missing_relation_properties)}",
                )
            )
        unexpected_relation_properties = sorted(
            key for key in edge_properties if key not in allowed_relation_properties
        )
        if unexpected_relation_properties:
            edge_property_errors += 1
            errors.append(
                ValidationMessage(
                    "unexpected_relationship_properties",
                    "Edge "
                    f"'{edge_id}' contains unexpected relationship properties: "
                    f"{', '.join(unexpected_relation_properties)}",
                )
            )

    checks["edge_endpoint_integrity"] = "pass" if endpoint_errors == 0 else "fail"
    checks["allowed_relation_types"] = "pass" if edge_type_errors == 0 else "fail"
    checks["allowed_relation_directions"] = "pass" if edge_direction_errors == 0 else "fail"
    checks["allowed_relationship_properties"] = (
        "pass" if edge_property_errors == 0 else "fail"
    )

    duplicate_edge_keys = [item for item, count in edge_keys.items() if count > 1]
    if duplicate_edge_keys:
        for from_id, to_id, edge_type, relation_name in duplicate_edge_keys:
            suffix = relation_name if relation_name else "<empty>"
            errors.append(
                ValidationMessage(
                    "duplicate_business_edge_key",
                    "Duplicate business edge key detected: "
                    f"{from_id}|{to_id}|{edge_type}|{suffix}",
                )
            )
        checks["duplicate_business_edge_key"] = "fail"
    else:
        checks["duplicate_business_edge_key"] = "pass"

    schema_errors = evaluate_schema_contamination(business_payload, nodes, forbidden_markers)
    errors.extend(schema_errors)
    if schema_errors:
        checks["no_top_nodes_in_business_graph"] = "fail"
        checks["no_top_to_business_edges"] = "fail"
    else:
        checks["no_top_nodes_in_business_graph"] = "pass"
        checks["no_top_to_business_edges"] = "pass"

    status = "fail"
    if not errors and warnings:
        status = "warning"
    elif not errors:
        status = "pass"

    timestamp = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    return {
        "meta": {
            "validated_at": timestamp,
            "validator_script": str(Path(__file__).resolve().as_posix()),
            "top_ontology_path": None,
        },
        "source": {
            "business_path": str(source_path.as_posix()),
            "process_name": process_name,
        },
        "summary": {
            "status": status,
            "delivery_ready": not errors,
            "node_count": len(nodes),
            "edge_count": len(edges),
            "error_count": len(errors),
            "warning_count": len(warnings),
        },
        "checks": checks,
        "errors": [message.__dict__ for message in errors],
        "warnings": [message.__dict__ for message in warnings],
    }


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def write_markdown(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    summary = payload["summary"]
    lines = [
        "# Business Ontology Validation",
        "",
        f"- validated_at: `{payload['meta']['validated_at']}`",
        f"- business_path: `{payload['source']['business_path']}`",
        f"- process_name: `{payload['source']['process_name'] or 'unknown'}`",
        f"- status: `{summary['status']}`",
        f"- delivery_ready: `{summary['delivery_ready']}`",
        f"- node_count: `{summary['node_count']}`",
        f"- edge_count: `{summary['edge_count']}`",
        f"- error_count: `{summary['error_count']}`",
        f"- warning_count: `{summary['warning_count']}`",
        "",
        "## Checks",
        "",
    ]
    for name, status in sorted(payload["checks"].items()):
        lines.append(f"- {name}: `{status}`")
    lines.append("")
    lines.append("## Errors")
    lines.append("")
    if payload["errors"]:
        for item in payload["errors"]:
            lines.append(f"- `{item['code']}`: {item['message']}")
    else:
        lines.append("- none")
    lines.append("")
    lines.append("## Warnings")
    lines.append("")
    if payload["warnings"]:
        for item in payload["warnings"]:
            lines.append(f"- `{item['code']}`: {item['message']}")
    else:
        lines.append("- none")
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate business ontology JSON against top ontology rules."
    )
    parser.add_argument("--top", required=True, help="Top ontology JSON path.")
    parser.add_argument("--business", required=True, help="Business ontology snapshot JSON path.")
    parser.add_argument(
        "--out",
        dest="report_json_compat",
        help="Compatibility alias for --report-json.",
    )
    parser.add_argument("--report-json", help="Write machine-readable report JSON to this path.")
    parser.add_argument("--report-md", help="Write markdown report to this path.")
    parser.add_argument("--process-name", help="Optional business process name for reports.")
    return parser.parse_args()


def main() -> int:
    namespace = parse_args()
    top_path = Path(namespace.top).resolve()
    business_path = Path(namespace.business).resolve()

    top_payload = load_top_json(top_path)
    constraints_payload = compile_constraints(top_payload, top_path)
    business_payload = load_json(business_path)
    report = validate_business_graph(
        constraints_payload,
        business_payload,
        business_path,
        namespace.process_name,
    )
    report["meta"]["top_ontology_path"] = str(top_path.as_posix())

    report_json_path = namespace.report_json or namespace.report_json_compat
    if report_json_path:
        write_json(Path(report_json_path).resolve(), report)
    if namespace.report_md:
        write_markdown(Path(namespace.report_md).resolve(), report)

    print(
        "Validation status: "
        f"{report['summary']['status']} "
        f"(delivery_ready={report['summary']['delivery_ready']})"
    )
    return 0 if report["summary"]["delivery_ready"] else 1


if __name__ == "__main__":
    sys.exit(main())
