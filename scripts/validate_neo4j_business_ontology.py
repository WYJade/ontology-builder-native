#!/usr/bin/env python3
"""Validate Neo4j business ontology data against top ontology rules with Cypher checks."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from compile_top_constraints import compile_constraints, load_json as load_top_json


@dataclass
class ValidationIssue:
    code: str
    message: str
    severity: str
    details: dict[str, Any]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate Neo4j business ontology data against top ontology rules."
    )
    parser.add_argument("--top", required=True, help="Top ontology JSON path.")
    parser.add_argument("--uri", required=True, help="Neo4j bolt URI.")
    parser.add_argument("--user", required=True, help="Neo4j username.")
    parser.add_argument("--password", required=True, help="Neo4j password.")
    parser.add_argument("--database", default="neo4j", help="Neo4j database name.")
    parser.add_argument("--report-json", help="Write machine-readable report JSON to this path.")
    parser.add_argument("--report-md", help="Write markdown report to this path.")
    parser.add_argument("--process-name", help="Optional business process name for reports.")
    parser.add_argument(
        "--sample-limit",
        type=int,
        help="Optional maximum sample rows returned per validation check.",
    )
    return parser.parse_args()


def ensure_object(value: Any, name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise SystemExit(f"Expected '{name}' to be an object.")
    return value


def ensure_list(value: Any, name: str) -> list[Any]:
    if not isinstance(value, list):
        raise SystemExit(f"Expected '{name}' to be a list.")
    return value


def sanitize_identifier(value: str, kind: str) -> str:
    if not value or not isinstance(value, str):
        raise SystemExit(f"Expected non-empty {kind}.")
    if "`" in value:
        raise SystemExit(f"Unsupported {kind} containing backtick: {value}")
    return value


def build_validation_contract(constraints_payload: dict[str, Any]) -> dict[str, Any]:
    constraints = ensure_object(constraints_payload.get("constraints"), "constraints")
    allowed_labels = sorted(
        sanitize_identifier(item, "label")
        for item in ensure_list(constraints.get("allowed_node_types", []), "allowed_node_types")
    )

    per_type_required = {
        sanitize_identifier(label, "label"): sorted(
            str(item)
            for item in ensure_list(keys, f"per_type_required_node_properties.{label}")
        )
        for label, keys in ensure_object(
            constraints.get("per_type_required_node_properties", {}),
            "per_type_required_node_properties",
        ).items()
    }
    per_type_allowed = {
        sanitize_identifier(label, "label"): sorted(
            str(item)
            for item in ensure_list(keys, f"per_type_allowed_node_properties.{label}")
        )
        for label, keys in ensure_object(
            constraints.get("per_type_allowed_node_properties", {}),
            "per_type_allowed_node_properties",
        ).items()
    }

    relation_rules_raw = ensure_object(constraints.get("relation_rules", {}), "relation_rules")
    relation_rules: dict[str, dict[str, Any]] = {}
    for key, value in relation_rules_raw.items():
        relation_rules[str(key)] = {
            "source_type": sanitize_identifier(str(value.get("source_type")), "source_type"),
            "relation_type": sanitize_identifier(str(value.get("relation_type")), "relation_type"),
            "target_type": sanitize_identifier(str(value.get("target_type")), "target_type"),
            "required_properties": sorted(
                str(item)
                for item in ensure_list(value.get("required_properties", []), f"{key}.required")
            ),
            "allowed_properties": sorted(
                str(item)
                for item in ensure_list(value.get("allowed_properties", []), f"{key}.allowed")
            ),
        }

    return {
        "allowed_labels": allowed_labels,
        "allowed_direction_keys": sorted(relation_rules),
        "allowed_relation_types": sorted(
            sanitize_identifier(item, "relation_type")
            for item in ensure_list(
                constraints.get("allowed_relation_types", []),
                "allowed_relation_types",
            )
        ),
        "per_type_required_node_properties": per_type_required,
        "per_type_allowed_node_properties": per_type_allowed,
        "relation_rules": relation_rules,
        "forbidden_node_markers": sorted(
            str(item)
            for item in ensure_list(
                ensure_object(constraints.get("neo4j_guards", {}), "neo4j_guards").get(
                    "forbidden_node_markers", []
                ),
                "neo4j_guards.forbidden_node_markers",
            )
        ),
    }


def issue(code: str, message: str, severity: str, **details: Any) -> ValidationIssue:
    return ValidationIssue(code=code, message=message, severity=severity, details=details)


def query(driver: Any, database: str, cypher: str, parameters: dict[str, Any]) -> list[dict[str, Any]]:
    with driver.session(database=database) as session:
        result = session.run(cypher, parameters)
        return [dict(record.data()) for record in result]


def with_optional_limit(cypher: str, sample_limit: int | None) -> str:
    if sample_limit is None:
        return cypher
    return f"{cypher}\n        LIMIT $sample_limit"


def collect_invalid_label_issues(
    driver: Any,
    database: str,
    contract: dict[str, Any],
    sample_limit: int | None,
) -> list[ValidationIssue]:
    parameters: dict[str, Any] = {
        "allowed_labels": contract["allowed_labels"],
    }
    if sample_limit is not None:
        parameters["sample_limit"] = sample_limit
    rows = query(
        driver,
        database,
        with_optional_limit(
            """
        MATCH (n)
        WITH n, labels(n) AS node_labels
        WITH n, node_labels, [label IN node_labels WHERE NOT label IN $allowed_labels] AS invalid_labels
        WHERE size(invalid_labels) > 0
        RETURN
          coalesce(n.uuid, n.id, n.name, elementId(n)) AS node_ref,
          node_labels,
          invalid_labels
        ORDER BY node_ref
        """,
            sample_limit,
        ),
        parameters,
    )
    return [
        issue(
            "invalid_node_label",
            f"Node '{row['node_ref']}' contains labels outside top ontology: {', '.join(row['invalid_labels'])}",
            "error",
            node_ref=row["node_ref"],
            node_labels=row["node_labels"],
            invalid_labels=row["invalid_labels"],
        )
        for row in rows
    ]


def collect_ambiguous_label_issues(
    driver: Any,
    database: str,
    contract: dict[str, Any],
    sample_limit: int | None,
) -> list[ValidationIssue]:
    parameters: dict[str, Any] = {
        "allowed_labels": contract["allowed_labels"],
    }
    if sample_limit is not None:
        parameters["sample_limit"] = sample_limit
    rows = query(
        driver,
        database,
        with_optional_limit(
            """
        MATCH (n)
        WITH n, [label IN labels(n) WHERE label IN $allowed_labels] AS matched_labels
        WHERE size(matched_labels) > 1
        RETURN
          coalesce(n.uuid, n.id, n.name, elementId(n)) AS node_ref,
          labels(n) AS node_labels,
          matched_labels
        ORDER BY node_ref
        """,
            sample_limit,
        ),
        parameters,
    )
    return [
        issue(
            "ambiguous_node_label",
            f"Node '{row['node_ref']}' must map to exactly one top class label.",
            "error",
            node_ref=row["node_ref"],
            node_labels=row["node_labels"],
            matched_labels=row["matched_labels"],
        )
        for row in rows
    ]


def collect_missing_label_issues(
    driver: Any,
    database: str,
    sample_limit: int | None,
) -> list[ValidationIssue]:
    parameters: dict[str, Any] = {}
    if sample_limit is not None:
        parameters["sample_limit"] = sample_limit
    rows = query(
        driver,
        database,
        with_optional_limit(
            """
        MATCH (n)
        WHERE size(labels(n)) = 0
        RETURN
          coalesce(n.uuid, n.id, n.name, elementId(n)) AS node_ref,
          labels(n) AS node_labels
        ORDER BY node_ref
        """,
            sample_limit,
        ),
        parameters,
    )
    return [
        issue(
            "missing_node_label",
            f"Node '{row['node_ref']}' has no label and cannot map to a top ontology class.",
            "error",
            node_ref=row["node_ref"],
            node_labels=row["node_labels"],
        )
        for row in rows
    ]


def collect_forbidden_schema_node_issues(
    driver: Any,
    database: str,
    contract: dict[str, Any],
    sample_limit: int | None,
) -> list[ValidationIssue]:
    parameters: dict[str, Any] = {
        "forbidden_labels": contract["forbidden_node_markers"],
    }
    if sample_limit is not None:
        parameters["sample_limit"] = sample_limit
    rows = query(
        driver,
        database,
        with_optional_limit(
            """
        MATCH (n)
        WITH n, labels(n) AS node_labels
        WITH n, node_labels, [label IN node_labels WHERE label IN $forbidden_labels] AS forbidden_labels
        WHERE size(forbidden_labels) > 0
        RETURN
          coalesce(n.uuid, n.id, n.name, elementId(n)) AS node_ref,
          node_labels,
          forbidden_labels
        ORDER BY node_ref
        """,
            sample_limit,
        ),
        parameters,
    )
    return [
        issue(
            "forbidden_schema_node",
            f"Node '{row['node_ref']}' contains schema label(s): {', '.join(row['forbidden_labels'])}",
            "error",
            node_ref=row["node_ref"],
            node_labels=row["node_labels"],
            forbidden_labels=row["forbidden_labels"],
        )
        for row in rows
    ]


def collect_node_property_issues(
    driver: Any,
    database: str,
    contract: dict[str, Any],
    sample_limit: int | None,
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    for label in contract["allowed_labels"]:
        required_keys = contract["per_type_required_node_properties"].get(label, [])
        allowed_keys = sorted(set(contract["per_type_allowed_node_properties"].get(label, [])))
        label_ref = sanitize_identifier(label, "label")
        parameters: dict[str, Any] = {
            "required_keys": required_keys,
            "allowed_keys": allowed_keys,
        }
        if sample_limit is not None:
            parameters["sample_limit"] = sample_limit
        rows = query(
            driver,
            database,
            with_optional_limit(
                f"""
            MATCH (n:`{label_ref}`)
            WITH
              n,
              [key IN $required_keys WHERE n[key] IS NULL OR trim(toString(n[key])) = ''] AS missing_keys,
              [key IN keys(n) WHERE NOT key IN $allowed_keys] AS unexpected_keys
            WHERE size(missing_keys) > 0 OR size(unexpected_keys) > 0
            RETURN
              coalesce(n.uuid, n.id, n.name, elementId(n)) AS node_ref,
              labels(n) AS node_labels,
              missing_keys,
              unexpected_keys,
              keys(n) AS property_keys
            ORDER BY node_ref
            """,
                sample_limit,
            ),
            parameters,
        )
        for row in rows:
            if row["missing_keys"]:
                issues.append(
                    issue(
                        "missing_required_node_properties",
                        f"Node '{row['node_ref']}' is missing required properties for label '{label}'.",
                        "error",
                        node_ref=row["node_ref"],
                        label=label,
                        node_labels=row["node_labels"],
                        missing_keys=row["missing_keys"],
                        property_keys=row["property_keys"],
                    )
                )
            if row["unexpected_keys"]:
                issues.append(
                    issue(
                        "unexpected_node_properties",
                        f"Node '{row['node_ref']}' contains properties outside top ontology for label '{label}'.",
                        "error",
                        node_ref=row["node_ref"],
                        label=label,
                        node_labels=row["node_labels"],
                        unexpected_keys=row["unexpected_keys"],
                        property_keys=row["property_keys"],
                    )
                )
    return issues


def collect_invalid_relationship_issues(
    driver: Any,
    database: str,
    contract: dict[str, Any],
    sample_limit: int | None,
) -> list[ValidationIssue]:
    parameters: dict[str, Any] = {
        "allowed_labels": contract["allowed_labels"],
        "allowed_direction_keys": contract["allowed_direction_keys"],
    }
    if sample_limit is not None:
        parameters["sample_limit"] = sample_limit
    rows = query(
        driver,
        database,
        with_optional_limit(
            """
        MATCH (a)-[r]->(b)
        WITH
          a,
          r,
          b,
          [label IN labels(a) WHERE label IN $allowed_labels] AS source_labels,
          [label IN labels(b) WHERE label IN $allowed_labels] AS target_labels
        WITH
          a,
          r,
          b,
          source_labels,
          target_labels,
          CASE WHEN size(source_labels) = 1 THEN source_labels[0] ELSE null END AS source_label,
          CASE WHEN size(target_labels) = 1 THEN target_labels[0] ELSE null END AS target_label
        WHERE
          source_label IS NULL
          OR target_label IS NULL
          OR NOT ((source_label + '|' + type(r) + '|' + target_label) IN $allowed_direction_keys)
        RETURN
          coalesce(a.uuid, a.id, a.name, elementId(a)) AS source_ref,
          labels(a) AS source_node_labels,
          source_labels,
          type(r) AS relation_type,
          keys(r) AS relationship_property_keys,
          coalesce(r.uuid, r.id, elementId(r)) AS relationship_ref,
          coalesce(b.uuid, b.id, b.name, elementId(b)) AS target_ref,
          labels(b) AS target_node_labels,
          target_labels
        ORDER BY relationship_ref
        """,
            sample_limit,
        ),
        parameters,
    )
    issues: list[ValidationIssue] = []
    for row in rows:
        relation_type = row["relation_type"]
        source_labels = row["source_labels"]
        target_labels = row["target_labels"]
        if relation_type not in contract["allowed_relation_types"]:
            issues.append(
                issue(
                    "invalid_relationship_type",
                    f"Relationship '{row['relationship_ref']}' uses type '{relation_type}' not defined in top ontology.",
                    "error",
                    relationship_ref=row["relationship_ref"],
                    relation_type=relation_type,
                    source_ref=row["source_ref"],
                    source_labels=row["source_node_labels"],
                    target_ref=row["target_ref"],
                    target_labels=row["target_node_labels"],
                )
            )
            continue
        if len(source_labels) != 1 or len(target_labels) != 1:
            issues.append(
                issue(
                    "invalid_relationship_endpoint_label",
                    f"Relationship '{row['relationship_ref']}' cannot resolve a unique top label on both endpoints.",
                    "error",
                    relationship_ref=row["relationship_ref"],
                    source_ref=row["source_ref"],
                    source_labels=row["source_node_labels"],
                    matched_source_labels=source_labels,
                    target_ref=row["target_ref"],
                    target_labels=row["target_node_labels"],
                    matched_target_labels=target_labels,
                )
            )
            continue
        issues.append(
            issue(
                "invalid_relationship_direction",
                "Relationship "
                f"'{row['relationship_ref']}' violates top ontology direction "
                f"'{source_labels[0]}|{relation_type}|{target_labels[0]}'.",
                "error",
                relationship_ref=row["relationship_ref"],
                relation_type=relation_type,
                source_ref=row["source_ref"],
                source_label=source_labels[0],
                target_ref=row["target_ref"],
                target_label=target_labels[0],
            )
        )
    return issues


def collect_relationship_property_issues(
    driver: Any,
    database: str,
    contract: dict[str, Any],
    sample_limit: int | None,
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    for key, rule in contract["relation_rules"].items():
        source_label = sanitize_identifier(rule["source_type"], "label")
        target_label = sanitize_identifier(rule["target_type"], "label")
        relation_type = sanitize_identifier(rule["relation_type"], "relation_type")
        allowed_keys = sorted(set(rule["allowed_properties"]))
        required_keys = rule["required_properties"]
        parameters: dict[str, Any] = {
            "required_keys": required_keys,
            "allowed_keys": allowed_keys,
        }
        if sample_limit is not None:
            parameters["sample_limit"] = sample_limit
        rows = query(
            driver,
            database,
            with_optional_limit(
                f"""
            MATCH (a:`{source_label}`)-[r:`{relation_type}`]->(b:`{target_label}`)
            WITH
              a,
              r,
              b,
              [key IN $required_keys WHERE r[key] IS NULL OR trim(toString(r[key])) = ''] AS missing_keys,
              [key IN keys(r) WHERE NOT key IN $allowed_keys] AS unexpected_keys
            WHERE size(missing_keys) > 0 OR size(unexpected_keys) > 0
            RETURN
              coalesce(r.uuid, r.id, elementId(r)) AS relationship_ref,
              coalesce(a.uuid, a.id, a.name, elementId(a)) AS source_ref,
              coalesce(b.uuid, b.id, b.name, elementId(b)) AS target_ref,
              missing_keys,
              unexpected_keys,
              keys(r) AS relationship_property_keys
            ORDER BY relationship_ref
            """,
                sample_limit,
            ),
            parameters,
        )
        for row in rows:
            if row["missing_keys"]:
                issues.append(
                    issue(
                        "missing_required_relationship_properties",
                        "Relationship "
                        f"'{row['relationship_ref']}' is missing required properties for rule '{key}'.",
                        "error",
                        relationship_ref=row["relationship_ref"],
                        rule_key=key,
                        source_ref=row["source_ref"],
                        target_ref=row["target_ref"],
                        missing_keys=row["missing_keys"],
                        relationship_property_keys=row["relationship_property_keys"],
                    )
                )
            if row["unexpected_keys"]:
                issues.append(
                    issue(
                        "unexpected_relationship_properties",
                        "Relationship "
                        f"'{row['relationship_ref']}' contains properties outside top ontology for rule '{key}'.",
                        "error",
                        relationship_ref=row["relationship_ref"],
                        rule_key=key,
                        source_ref=row["source_ref"],
                        target_ref=row["target_ref"],
                        unexpected_keys=row["unexpected_keys"],
                        relationship_property_keys=row["relationship_property_keys"],
                    )
                )
    return issues


def summarize_checks(issues: list[ValidationIssue]) -> dict[str, str]:
    error_codes = {item.code for item in issues if item.severity == "error"}
    return {
        "allowed_node_labels": "fail" if "invalid_node_label" in error_codes else "pass",
        "single_top_label_per_node": (
            "fail"
            if {
                "ambiguous_node_label",
                "missing_node_label",
            }
            & error_codes
            else "pass"
        ),
        "no_schema_nodes_in_business_graph": (
            "fail" if "forbidden_schema_node" in error_codes else "pass"
        ),
        "node_properties_match_top": (
            "fail"
            if {
                "missing_required_node_properties",
                "unexpected_node_properties",
            }
            & error_codes
            else "pass"
        ),
        "relationship_types_match_top": (
            "fail" if "invalid_relationship_type" in error_codes else "pass"
        ),
        "relationship_directions_match_top": (
            "fail"
            if {
                "invalid_relationship_direction",
                "invalid_relationship_endpoint_label",
            }
            & error_codes
            else "pass"
        ),
        "relationship_properties_match_top": (
            "fail"
            if {
                "missing_required_relationship_properties",
                "unexpected_relationship_properties",
            }
            & error_codes
            else "pass"
        ),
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
        "# Neo4j Business Ontology Validation",
        "",
        f"- validated_at: `{payload['meta']['validated_at']}`",
        f"- top_ontology_path: `{payload['meta']['top_ontology_path']}`",
        f"- validator_script: `{payload['meta']['validator_script']}`",
        f"- process_name: `{payload['source']['process_name'] or 'unknown'}`",
        f"- neo4j_uri: `{payload['source']['neo4j']['uri']}`",
        f"- database: `{payload['source']['neo4j']['database']}`",
        f"- status: `{summary['status']}`",
        f"- delivery_ready: `{summary['delivery_ready']}`",
        f"- error_count: `{summary['error_count']}`",
        f"- warning_count: `{summary['warning_count']}`",
        "",
        "## Checks",
        "",
    ]
    for name, status in sorted(payload["checks"].items()):
        lines.append(f"- {name}: `{status}`")
    lines.extend(["", "## Errors", ""])
    if payload["errors"]:
        for item in payload["errors"]:
            lines.append(f"- `{item['code']}`: {item['message']}")
    else:
        lines.append("- none")
    lines.extend(["", "## Warnings", ""])
    if payload["warnings"]:
        for item in payload["warnings"]:
            lines.append(f"- `{item['code']}`: {item['message']}")
    else:
        lines.append("- none")
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    namespace = parse_args()
    top_path = Path(namespace.top).resolve()

    top_payload = load_top_json(top_path)
    constraints_payload = compile_constraints(top_payload, top_path)
    contract = build_validation_contract(constraints_payload)

    try:
        from neo4j import GraphDatabase
    except ImportError as exc:
        raise SystemExit(
            "The 'neo4j' package is required for Neo4j validation. "
            "Install it before running validate_neo4j_business_ontology.py."
        ) from exc

    driver = GraphDatabase.driver(namespace.uri, auth=(namespace.user, namespace.password))
    try:
        issues: list[ValidationIssue] = []
        issues.extend(
            collect_invalid_label_issues(
                driver,
                namespace.database,
                contract,
                namespace.sample_limit,
            )
        )
        issues.extend(
            collect_ambiguous_label_issues(
                driver,
                namespace.database,
                contract,
                namespace.sample_limit,
            )
        )
        issues.extend(
            collect_missing_label_issues(
                driver,
                namespace.database,
                namespace.sample_limit,
            )
        )
        issues.extend(
            collect_forbidden_schema_node_issues(
                driver,
                namespace.database,
                contract,
                namespace.sample_limit,
            )
        )
        issues.extend(
            collect_node_property_issues(
                driver,
                namespace.database,
                contract,
                namespace.sample_limit,
            )
        )
        issues.extend(
            collect_invalid_relationship_issues(
                driver,
                namespace.database,
                contract,
                namespace.sample_limit,
            )
        )
        issues.extend(
            collect_relationship_property_issues(
                driver,
                namespace.database,
                contract,
                namespace.sample_limit,
            )
        )
    finally:
        driver.close()

    errors = [item for item in issues if item.severity == "error"]
    warnings = [item for item in issues if item.severity == "warning"]
    status = "fail"
    if not errors and warnings:
        status = "warning"
    elif not errors:
        status = "pass"

    timestamp = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    report = {
        "meta": {
            "validated_at": timestamp,
            "validator_script": str(Path(__file__).resolve().as_posix()),
            "top_ontology_path": str(top_path.as_posix()),
        },
        "source": {
            "process_name": namespace.process_name,
            "neo4j": {
                "uri": namespace.uri,
                "database": namespace.database,
            },
        },
        "summary": {
            "status": status,
            "delivery_ready": not errors,
            "error_count": len(errors),
            "warning_count": len(warnings),
        },
        "checks": summarize_checks(issues),
        "errors": [
            {
                "code": item.code,
                "message": item.message,
                "details": item.details,
            }
            for item in errors
        ],
        "warnings": [
            {
                "code": item.code,
                "message": item.message,
                "details": item.details,
            }
            for item in warnings
        ],
    }

    if namespace.report_json:
        write_json(Path(namespace.report_json).resolve(), report)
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
