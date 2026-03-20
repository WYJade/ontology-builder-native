#!/usr/bin/env python3
"""Export Neo4j business graph + top ontology JSON → OntologyStudio import package.

Usage:
    python neo4j_to_studio_import.py \
        --top-json ontology-work/outputs/top-ontology.json \
        --uri bolt://localhost:27687 --user neo4j --password 'xxx' \
        --config neo4j-export-config-example.json \
        --output ontology-work/outputs/ontology-studio-import.json \
        --pretty
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
from uuid import uuid4

from neo4j import GraphDatabase

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Properties managed by the platform; never appear in business node output
RESERVED_NODE_KEYS = {"id", "uuid", "node_type", "version_id", "custom_properties"}

DEFAULT_NAME_KEYS = ["name", "title", "code", "id"]
DEFAULT_DESC_KEYS = ["description", "desc", "remark", "summary"]
DEFAULT_CONTENT_KEYS = ["content", "body", "text", "detail", "details"]
DEFAULT_RELATION_NAME_KEYS = ["relation_name", "name", "label"]
DEFAULT_IGNORE_LABELS = {"__Node__"}


class TransformError(Exception):
    pass


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass
class SourceNode:
    element_id: str
    labels: List[str]
    properties: Dict[str, Any]


@dataclass
class SourceRelationship:
    start_element_id: str
    end_element_id: str
    rel_type: str
    properties: Dict[str, Any]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _normalize_value(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, dict):
        return {str(k): _normalize_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_normalize_value(i) for i in value]
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _load_json(path: str) -> Dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def _pick_first(properties: Dict[str, Any], keys: List[str]) -> str:
    for key in keys:
        value = _normalize_value(properties.get(key))
        if value is not None and str(value).strip():
            return str(value).strip()
    return ""


# ---------------------------------------------------------------------------
# Top ontology parser — extract constraints for validation
#
# Supports the classmate format used by actual top ontology files.
# The raw JSON is passed through as-is for ontology.top in the output.
# ---------------------------------------------------------------------------

def _parse_top_constraints(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Parse top ontology JSON and return validation constraints.

    Returns dict with:
        allowed_labels: set of class names
        allowed_props: {class_name: set of property_key}
        required_props: {class_name: set of required property_key}
        allowed_rels: set of (source, target, type) tuples
    """
    classmate = raw.get("classmate") or raw.get("classes")
    if not isinstance(classmate, list):
        raise TransformError("Top ontology JSON must contain 'classmate' or 'classes' list.")

    allowed_labels: Set[str] = set()
    allowed_props: Dict[str, Set[str]] = {}
    required_props: Dict[str, Set[str]] = {}
    # Build alias map: id or name → canonical name
    alias_map: Dict[str, str] = {}

    for item in classmate:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        if not name:
            raise TransformError("Each top ontology class requires a non-empty 'name'.")
        allowed_labels.add(name)
        alias_map[name] = name
        class_id = str(item.get("id") or "").strip()
        if class_id and class_id != name:
            alias_map[class_id] = name

        props_list = item.get("business_ontology_properties_list") or item.get("properties") or []
        prop_keys: Set[str] = set()
        req_keys: Set[str] = set()
        if isinstance(props_list, list):
            for prop in props_list:
                if isinstance(prop, dict):
                    key = str(prop.get("property_key") or prop.get("attribute") or "").strip()
                    if key and key != "version_id":
                        prop_keys.add(key)
                        # Determine required: explicit bool > note parsing > default true
                        if isinstance(prop.get("required"), bool):
                            if prop["required"]:
                                req_keys.add(key)
                        elif isinstance(prop.get("note"), str) and "optional" in prop["note"].lower().split(";")[0].lower():
                            pass  # optional
                        else:
                            req_keys.add(key)
                elif isinstance(prop, str) and prop.strip():
                    prop_keys.add(prop.strip())
                    req_keys.add(prop.strip())
        allowed_props[name] = prop_keys
        required_props[name] = req_keys

    # Parse relationships → allowed (source, target, type) tuples
    allowed_rels: Set[Tuple[str, str, str]] = set()
    for rel in raw.get("relationships") or []:
        if not isinstance(rel, dict):
            continue
        source = str(rel.get("source") or "").strip()
        target = str(rel.get("target") or "").strip()
        source_name = alias_map.get(source)
        target_name = alias_map.get(target)
        if not source_name or not target_name:
            raise TransformError(f"Top relation '{source}->{target}' references undeclared class.")
        for rtype in rel.get("relationtype") or []:
            rtype = str(rtype).strip()
            if rtype:
                allowed_rels.add((source_name, target_name, rtype))

    return {
        "allowed_labels": allowed_labels,
        "allowed_props": allowed_props,
        "required_props": required_props,
        "allowed_rels": allowed_rels,
    }


# ---------------------------------------------------------------------------
# Neo4j fetch
# ---------------------------------------------------------------------------

def _fetch_graph(uri: str, user: str, password: str, database: str) -> Tuple[List[SourceNode], List[SourceRelationship]]:
    driver = GraphDatabase.driver(uri, auth=(user, password))
    try:
        with driver.session(database=database) as session:
            node_rows = list(session.run(
                "MATCH (n) RETURN elementId(n) AS eid, labels(n) AS labels, properties(n) AS props"
            ))
            rel_rows = list(session.run(
                "MATCH (a)-[r]->(b) "
                "RETURN elementId(a) AS sid, elementId(b) AS eid, type(r) AS rtype, properties(r) AS props"
            ))
    finally:
        driver.close()

    nodes = [
        SourceNode(row["eid"], list(row["labels"] or []), _normalize_value(dict(row["props"] or {})))
        for row in node_rows
    ]
    rels = [
        SourceRelationship(row["sid"], row["eid"], str(row["rtype"]), _normalize_value(dict(row["props"] or {})))
        for row in rel_rows
    ]
    return nodes, rels


# ---------------------------------------------------------------------------
# Transform
# ---------------------------------------------------------------------------

def _ensure_classmate_ids(raw_top: Dict[str, Any]) -> Dict[str, Any]:
    """Ensure each classmate/classes entry has an 'id' field (defaults to 'name').

    The platform's _build_flattened_relationships uses item.get("id") to build
    its node_map. Without 'id', the map is empty and all top relationships are lost.
    """
    import copy
    out = copy.deepcopy(raw_top)
    for key in ("classmate", "classes"):
        items = out.get(key)
        if not isinstance(items, list):
            continue
        for item in items:
            if isinstance(item, dict) and not item.get("id"):
                item["id"] = item.get("name", "")
    return out


def _extract_id(props: Dict[str, Any], element_id: str) -> str:
    for key in ("id", "uuid"):
        val = props.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return str(element_id).strip()


def _build_business_properties(
    source: Dict[str, Any],
    top_name: str,
    node_name: str,
    constraints: Dict[str, Any],
    desc_keys: List[str],
    content_keys: List[str],
    strict: bool = False,
) -> Optional[Dict[str, Any]]:
    """Build business node properties strictly from top ontology declarations.

    Returns None in non-strict mode when required properties are missing.
    """
    allowed = constraints["allowed_props"].get(top_name, set())
    required = constraints["required_props"].get(top_name, set())
    if not allowed:
        raise TransformError(f"Top class '{top_name}' declares no business properties.")

    normalized = _normalize_value(dict(source))
    # Check for undeclared properties (excluding platform-reserved keys)
    custom_keys = {k for k in normalized if k not in RESERVED_NODE_KEYS}
    undeclared = sorted(k for k in custom_keys if k not in allowed)
    if undeclared:
        raise TransformError(f"Node '{node_name}' ({top_name}) has undeclared properties: {', '.join(undeclared)}")

    result: Dict[str, Any] = {}
    for key in sorted(allowed):
        if key == "name":
            result[key] = node_name
        elif key == "description":
            val = _pick_first(source, desc_keys)
            if not val and key in required:
                if strict:
                    raise TransformError(f"Node '{node_name}' missing required property 'description'.")
                print(f"WARN: Node '{node_name}' ({top_name}) missing 'description', skipped", file=sys.stderr)
                return None
            if val:
                result[key] = val
        elif key == "content":
            val = _pick_first(source, content_keys)
            if not val and key in required:
                if strict:
                    raise TransformError(f"Node '{node_name}' missing required property 'content'.")
                print(f"WARN: Node '{node_name}' ({top_name}) missing 'content', skipped", file=sys.stderr)
                return None
            if val:
                result[key] = val
        else:
            val = normalized.get(key)
            if (val is None or (isinstance(val, str) and not val.strip())) and key in required:
                if strict:
                    raise TransformError(f"Node '{node_name}' missing required property '{key}'.")
                print(f"WARN: Node '{node_name}' ({top_name}) missing '{key}', skipped", file=sys.stderr)
                return None
            if val is not None and not (isinstance(val, str) and not val.strip()):
                result[key] = val
    return result


def _dedupe_names(nodes: List[Dict[str, Any]]) -> None:
    """Ensure business node names are unique within the package."""
    used: Set[str] = set()
    for node in nodes:
        name = node["properties"].get("name", "")
        if name not in used:
            used.add(name)
            continue
        sid = node.get("id", "")
        label = (node.get("labels") or [""])[0]
        for candidate in [f"{name} [{sid}]", f"{name} ({label})", f"{name} ({label}:{sid})"]:
            if candidate not in used:
                node["properties"]["name"] = candidate
                used.add(candidate)
                break
        else:
            raise TransformError(f"Unable to dedupe node name: {name}")


def transform(
    nodes: List[SourceNode],
    rels: List[SourceRelationship],
    raw_top: Dict[str, Any],
    constraints: Dict[str, Any],
    config: Dict[str, Any],
    version_id: str,
    ontology_name: str,
    source_name: str,
    strict: bool = False,
) -> Dict[str, Any]:
    # Config
    name_keys = config.get("node_name_keys") or DEFAULT_NAME_KEYS
    desc_keys = config.get("node_description_keys") or DEFAULT_DESC_KEYS
    content_keys = config.get("node_content_keys") or DEFAULT_CONTENT_KEYS
    rel_name_keys = config.get("relation_name_keys") or DEFAULT_RELATION_NAME_KEYS
    ignore_labels = set(config.get("ignore_labels") or []) | DEFAULT_IGNORE_LABELS
    label_alias = config.get("label_alias_map") or {}
    rel_type_map = config.get("relationship_type_map") or {}
    rel_desc_map = config.get("relationship_description_map") or {}
    fill_missing = config.get("fill_missing_relation_name", True)
    dedupe_suffix = config.get("dedupe_relation_name_suffix", True)
    label_priority = config.get("label_priority") or []

    allowed_labels = constraints["allowed_labels"]
    allowed_rels = constraints["allowed_rels"]

    # --- Business Nodes ---
    prepared: List[Dict[str, Any]] = []
    lookup: Dict[str, Dict[str, Any]] = {}

    for node in nodes:
        # Pick primary label
        filtered = [lb for lb in node.labels if lb and lb not in ignore_labels]
        if not filtered:
            continue  # all labels ignored, skip node
        primary = next((lb for lb in label_priority if lb in filtered), sorted(filtered)[0])
        top_name = label_alias.get(primary, primary)

        if top_name not in allowed_labels:
            raise TransformError(f"Label '{primary}' → '{top_name}' not declared in top ontology.")

        bid = _extract_id(node.properties, node.element_id)
        name = _pick_first(node.properties, name_keys) or f"{primary}-{node.element_id}"
        props = _build_business_properties(node.properties, top_name, name, constraints, desc_keys, content_keys, strict=strict)
        if props is None:
            continue  # non-strict mode: skip node with missing required props
        studio_node = {"id": bid, "labels": [top_name], "properties": props}
        prepared.append(studio_node)
        lookup[node.element_id] = studio_node

    _dedupe_names(prepared)

    # --- Business Relationships ---
    biz_rels: List[Dict[str, Any]] = []
    seen: Set[Tuple[str, str, str, str]] = set()
    dup_counters: Dict[Tuple[str, str, str, str], int] = defaultdict(int)

    for rel in rels:
        start = lookup.get(rel.start_element_id)
        end = lookup.get(rel.end_element_id)
        if not start or not end:
            continue

        s_top, e_top = start["labels"][0], end["labels"][0]
        target_type = rel_type_map.get(rel.rel_type, rel.rel_type)

        if (s_top, e_top, target_type) not in allowed_rels:
            raise TransformError(f"Relationship '{s_top}-[{target_type}]->{e_top}' not declared in top ontology.")

        # Description
        desc = _pick_first(rel.properties, ["description", "desc", "remark", "summary"])
        if not desc:
            desc = rel_desc_map.get(rel.rel_type, "")

        # Relation name
        rname: Optional[str] = _pick_first(rel.properties, rel_name_keys) or None
        if not rname and fill_missing:
            rname = rel.rel_type

        # Dedupe business key
        bkey = (start["id"], end["id"], target_type, rname or "")
        if bkey in seen and rname and dedupe_suffix:
            dup_counters[bkey] += 1
            rname = f"{rname}#{dup_counters[bkey] + 1}"
            bkey = (start["id"], end["id"], target_type, rname)
        if bkey in seen:
            continue
        seen.add(bkey)

        entry: Dict[str, Any] = {
            "id": str(uuid4()),
            "type": target_type,
            "start": {"id": start["id"], "name": start["properties"]["name"]},
            "end": {"id": end["id"], "name": end["properties"]["name"]},
        }
        if desc:
            entry["description"] = desc
        if rname:
            entry["relation_name"] = rname
        biz_rels.append(entry)

    # --- Assemble package ---
    # Ensure each classmate entry has "id" = "name" so the platform's
    # _build_flattened_relationships can build its node_map lookup.
    top_out = _ensure_classmate_ids(raw_top)

    return {
        "meta": {
            "format_version": "2.0",
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "source": {
                "ontology_base_id": "generated-from-neo4j",
                "effective_version_id": version_id,
                "ontology_base_name": ontology_name,
                "origin": source_name,
            },
        },
        "ontology": {
            "top": top_out,
            "business": {
                "nodes": prepared,
                "relationships": biz_rels,
            },
        },
        "cq": {"items": []},
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Neo4j + top ontology → OntologyStudio import JSON")
    parser.add_argument("--top-json", required=True, help="Top ontology JSON path (classmate format)")
    parser.add_argument("--uri", required=True, help="Neo4j bolt URI")
    parser.add_argument("--user", required=True, help="Neo4j username")
    parser.add_argument("--password", required=True, help="Neo4j password")
    parser.add_argument("--database", default="neo4j", help="Neo4j database name")
    parser.add_argument("--config", help="JSON config for label/type mappings")
    parser.add_argument("--output", required=True, help="Output JSON path")
    parser.add_argument("--version-id", default="imported")
    parser.add_argument("--ontology-name", default="GeneratedOntology")
    parser.add_argument("--source-name", default="neo4j")
    parser.add_argument("--pretty", action="store_true")
    parser.add_argument("--strict", action="store_true", help="Fail on missing required properties (default: warn and skip)")
    args = parser.parse_args()

    config = _load_json(args.config) if args.config else {}
    raw_top = _load_json(args.top_json)
    constraints = _parse_top_constraints(raw_top)

    nodes, rels = _fetch_graph(args.uri, args.user, args.password, args.database)
    package = transform(nodes, rels, raw_top, constraints, config, args.version_id, args.ontology_name, args.source_name, strict=args.strict)

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(package, ensure_ascii=False, indent=2 if args.pretty else None), encoding="utf-8")

    print(json.dumps({
        "output": str(out),
        "top_classes": len(constraints["allowed_labels"]),
        "business_nodes": len(package["ontology"]["business"]["nodes"]),
        "business_relationships": len(package["ontology"]["business"]["relationships"]),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
