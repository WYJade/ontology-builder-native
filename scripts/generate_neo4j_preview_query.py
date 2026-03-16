#!/usr/bin/env python3
"""Generate read-only Cypher queries for Neo4j business ontology preview."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from compile_top_constraints import compile_constraints, load_json as load_top_json
from validate_business_ontology import extract_graph


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate a read-only Cypher query for Neo4j preview."
    )
    parser.add_argument("--top", required=True, help="Top ontology JSON path.")
    parser.add_argument(
        "--business",
        help="Business ontology JSON path. Recommended when previewing the current inserted batch.",
    )
    parser.add_argument(
        "--intent",
        default="查看当前插入数据",
        help="Natural-language preview intent from the user.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=100,
        help="Maximum number of rows to return in preview queries.",
    )
    return parser.parse_args()


def load_json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError as exc:
        raise SystemExit(f"JSON file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid JSON in {path}: {exc}") from exc
def normalize_text(value: str) -> str:
    return " ".join(value.lower().replace("_", " ").split())


def collect_batch_context(business_payload: dict[str, Any]) -> dict[str, Any]:
    nodes, edges = extract_graph(business_payload)
    node_names: list[str] = []
    node_types: list[str] = []
    for node in nodes:
        node_type = node.get("type")
        if isinstance(node_type, str) and node_type.strip():
            node_types.append(node_type.strip())
        properties = node.get("properties", {})
        if isinstance(properties, dict):
            name = properties.get("name")
            if isinstance(name, str) and name.strip():
                node_names.append(name.strip())

    return {
        "nodes": nodes,
        "edges": edges,
        "node_names": sorted(dict.fromkeys(node_names)),
        "node_types": sorted(dict.fromkeys(node_types)),
    }


def match_types(intent: str, class_index: dict[str, dict[str, Any]]) -> list[str]:
    normalized_intent = normalize_text(intent)
    matched: list[str] = []
    for class_name, meta in class_index.items():
        candidates = {normalize_text(class_name)}
        for alias in meta.get("aliases", []):
            candidates.add(normalize_text(str(alias)))
        if any(candidate and candidate in normalized_intent for candidate in candidates):
            matched.append(class_name)
    return sorted(dict.fromkeys(matched))


def match_names(intent: str, node_names: list[str]) -> list[str]:
    normalized_intent = normalize_text(intent)
    matched = [name for name in node_names if normalize_text(name) in normalized_intent]
    return sorted(dict.fromkeys(matched))


def build_query(
    intent: str,
    limit: int,
    class_index: dict[str, dict[str, str]],
    batch_context: dict[str, Any],
) -> dict[str, Any]:
    matched_names = match_names(intent, batch_context["node_names"])
    matched_types = match_types(intent, class_index)

    if matched_names:
        title = "Preview matched business nodes by name"
        cypher = (
            "MATCH (n)\n"
            "WHERE n.name IN $names\n"
            "OPTIONAL MATCH (n)-[r]-(m)\n"
            "RETURN n, r, m\n"
            "LIMIT $limit"
        )
        params = {"names": matched_names, "limit": limit}
        reasoning = "Matched the user's request against names from the current business ontology batch."
        return {
            "title": title,
            "cypher": cypher,
            "params": params,
            "reasoning": reasoning,
            "matched_names": matched_names,
            "matched_types": matched_types,
        }

    if matched_types:
        title = "Preview matched business nodes by type"
        cypher = (
            "MATCH (n)\n"
            "WHERE any(label IN labels(n) WHERE label IN $labels)\n"
            "OPTIONAL MATCH (n)-[r]-(m)\n"
            "RETURN n, r, m\n"
            "LIMIT $limit"
        )
        params = {"labels": matched_types, "limit": limit}
        reasoning = "Matched the user's request against known top ontology class names or aliases."
        return {
            "title": title,
            "cypher": cypher,
            "params": params,
            "reasoning": reasoning,
            "matched_names": matched_names,
            "matched_types": matched_types,
        }

    if batch_context["node_names"]:
        title = "Preview current inserted batch"
        cypher = (
            "MATCH (n)\n"
            "WHERE n.name IN $names\n"
            "OPTIONAL MATCH (n)-[r]-(m)\n"
            "RETURN n, r, m\n"
            "LIMIT $limit"
        )
        params = {"names": batch_context["node_names"], "limit": limit}
        reasoning = (
            "No specific entities were matched in the request, so the query previews all node names "
            "present in the current business ontology batch."
        )
        return {
            "title": title,
            "cypher": cypher,
            "params": params,
            "reasoning": reasoning,
            "matched_names": matched_names,
            "matched_types": matched_types,
        }

    title = "Preview current business graph"
    cypher = "MATCH (n) OPTIONAL MATCH (n)-[r]-(m) RETURN n, r, m LIMIT $limit"
    params = {"limit": limit}
    reasoning = "Falling back to a generic read-only graph preview because no batch context was available."
    return {
        "title": title,
        "cypher": cypher,
        "params": params,
        "reasoning": reasoning,
        "matched_names": matched_names,
        "matched_types": matched_types,
    }


def main() -> None:
    args = parse_args()

    top_payload = load_top_json(Path(args.top))
    constraints_payload = compile_constraints(top_payload, Path(args.top))
    constraints = constraints_payload.get("constraints", {})
    class_name_aliases = constraints.get("class_name_aliases", {})
    class_index = {
        str(class_name): {
            "name": str(class_name),
            "description": "",
            "aliases": list(class_name_aliases.get(class_name, [])),
        }
        for class_name in constraints.get("top_class_names", constraints.get("allowed_node_types", []))
    }

    business_payload: dict[str, Any] = {}
    if args.business:
        business_payload = load_json(Path(args.business))

    batch_context = collect_batch_context(business_payload) if business_payload else {
        "nodes": [],
        "edges": [],
        "node_names": [],
        "node_types": [],
    }
    query_payload = build_query(args.intent, args.limit, class_index, batch_context)

    result = {
        "intent": args.intent,
        "limit": args.limit,
        "business_context": {
            "node_count": len(batch_context["nodes"]),
            "edge_count": len(batch_context["edges"]),
            "node_names": batch_context["node_names"],
            "node_types": batch_context["node_types"],
        },
        "query": query_payload,
        "safety_note": "Generated Cypher is read-only and intended for Neo4j Browser preview.",
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
