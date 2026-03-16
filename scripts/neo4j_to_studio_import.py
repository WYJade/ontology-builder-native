#!/usr/bin/env python3
from __future__ import annotations

import argparse
import copy
import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple
from uuid import NAMESPACE_URL, uuid4, uuid5

from neo4j import GraphDatabase

RESERVED_NODE_KEYS = {"uuid", "name", "node_type", "description", "version_id", "custom_properties"}
RESERVED_TOP_CUSTOM_PROPERTY_KEYS = {"uuid", "name", "description", "node_type", "version_id"}
DEFAULT_NAME_KEYS = ["name", "title", "code", "id"]
DEFAULT_DESC_KEYS = ["description", "desc", "remark", "summary"]
DEFAULT_RELATION_NAME_KEYS = ["relation_name", "name", "label"]
DEFAULT_IGNORE_LABELS = {"__Node__"}
TOP_LABEL_TO_NODE_TYPE = {
    "TopObject": "top_object",
    "TopProcess": "top_process",
    "TopCompetency": "top_competency",
}
BUSINESS_KIND_TO_NODE_TYPE = {
    "object": "business_object",
    "process": "business_process",
    "competency": "business_competency",
}
BUSINESS_KIND_TO_TOP_LABEL = {
    "object": "TopObject",
    "process": "TopProcess",
    "competency": "TopCompetency",
}
RESERVED_RELATIONSHIP_KEYS = {"uuid", "type", "description", "start", "end", "relation_name", "version_id"}


def normalize_value(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, dict):
        return {str(key): normalize_value(val) for key, val in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [normalize_value(item) for item in value]
    if hasattr(value, "iso_format"):
        return value.iso_format()
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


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


class TransformError(Exception):
    pass


def load_json(path: str) -> Dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def infer_top_kind(class_name: str, explicit_kind: Optional[str] = None) -> str:
    if explicit_kind:
        kind = explicit_kind.strip().lower()
        if kind in BUSINESS_KIND_TO_NODE_TYPE:
            return kind

    probe = f"{class_name}".replace("-", "_").lower()
    if any(token in probe for token in ("process", "workflow", "procedure", "flow")):
        return "process"
    if any(token in probe for token in ("competency", "ability", "capability", "skill", "rule")):
        return "competency"
    return "object"


class StudioImportTransformer:
    def __init__(
        self,
        config: Dict[str, Any],
        version_id: str,
        ontology_name: str,
        source_name: str,
        top_schema: Optional[Dict[str, Any]] = None,
    ):
        self.config = config or {}
        self.version_id = version_id
        self.ontology_name = ontology_name
        self.source_name = source_name
        self.top_schema = top_schema
        self.name_keys = self.config.get("node_name_keys") or DEFAULT_NAME_KEYS
        self.desc_keys = self.config.get("node_description_keys") or DEFAULT_DESC_KEYS
        self.rel_name_keys = self.config.get("relation_name_keys") or DEFAULT_RELATION_NAME_KEYS
        self.ignore_labels = set(self.config.get("ignore_labels") or []) | DEFAULT_IGNORE_LABELS
        self.label_kind_map = self.config.get("label_kind_map") or {}
        self.label_alias_map = self.config.get("label_alias_map") or {}
        self.top_class_kind_map = self.config.get("top_class_kind_map") or {}
        self.relationship_type_map = self.config.get("relationship_type_map") or {}
        self.relationship_description_map = self.config.get("relationship_description_map") or {}
        self.default_kind = self.config.get("default_kind", "object")
        self.uuid_namespace = self.config.get("uuid_namespace", "https://ontology-studio-import.local")
        self.dedupe_relation_name_suffix = self.config.get("dedupe_relation_name_suffix", True)
        self.fill_missing_relation_name = self.config.get("fill_missing_relation_name", True)

    def transform(self, nodes: List[SourceNode], relationships: List[SourceRelationship]) -> Dict[str, Any]:
        prepared_nodes: List[Dict[str, Any]] = []
        if self.top_schema:
            top_index = copy.deepcopy(self.top_schema["top_index"])
        else:
            top_index = {}
        observed_custom_keys: Dict[str, set[str]] = defaultdict(set)
        node_lookup: Dict[str, Dict[str, Any]] = {}

        for node in nodes:
            primary_label = self._pick_primary_label(node.labels)
            top_name = self.label_alias_map.get(primary_label, primary_label)
            if self.top_schema:
                if top_name not in top_index:
                    raise TransformError(
                        f"Label '{primary_label}' resolved to top class '{top_name}', which is not declared in top ontology."
                    )
                business_kind = self.top_schema["class_kind_by_name"][top_name]
            else:
                business_kind = self._resolve_kind(primary_label)
                top_label = BUSINESS_KIND_TO_TOP_LABEL[business_kind]
                top_node_type = TOP_LABEL_TO_NODE_TYPE[top_label]
                top_index.setdefault(
                    top_name,
                    {
                        "labels": [top_label],
                        "properties": {
                            "uuid": self._stable_uuid(f"top:{top_name}"),
                            "name": top_name,
                            "node_type": top_node_type,
                            "description": self._top_description(top_name, business_kind),
                            "custom_properties": [],
                            "version_id": self.version_id,
                        },
                    },
                )

            business_uuid = self._extract_or_make_uuid(node.properties, node.element_id)
            name = self._pick_name(node.properties, primary_label, node.element_id)
            description = self._pick_description(node.properties)

            flattened_props = normalize_value(dict(node.properties))
            flattened_props["uuid"] = business_uuid
            flattened_props["name"] = name
            flattened_props["node_type"] = BUSINESS_KIND_TO_NODE_TYPE[business_kind]
            flattened_props["description"] = description
            flattened_props["version_id"] = self.version_id

            for key in list(flattened_props.keys()):
                if key in RESERVED_NODE_KEYS:
                    continue
                if self.top_schema:
                    allowed_keys = self.top_schema["allowed_node_properties"].get(top_name, set())
                    if key not in allowed_keys:
                        raise TransformError(
                            f"Node '{name}' with top class '{top_name}' uses undeclared property '{key}' not allowed by top ontology."
                        )
                observed_custom_keys[top_name].add(key)

            studio_node = {
                "labels": [top_name],
                "properties": flattened_props,
            }
            prepared_nodes.append(studio_node)
            node_lookup[node.element_id] = studio_node

        self._dedupe_business_node_names(prepared_nodes, top_index)

        if not self.top_schema:
            for top_name, keys in observed_custom_keys.items():
                top_index[top_name]["properties"]["custom_properties"] = [
                    {"attribute": key} for key in sorted(keys)
                ]

        top_relationships: List[Dict[str, Any]] = (
            copy.deepcopy(self.top_schema["top_relationships"]) if self.top_schema else []
        )
        business_relationships: List[Dict[str, Any]] = []
        top_seen: set[Tuple[str, str, str]] = (
            set(self.top_schema["allowed_relationships"]) if self.top_schema else set()
        )
        business_seen: set[Tuple[str, str, str, str]] = set()
        duplicate_counters: Dict[Tuple[str, str, str, str], int] = defaultdict(int)

        for rel in relationships:
            start_node = node_lookup.get(rel.start_element_id)
            end_node = node_lookup.get(rel.end_element_id)
            if not start_node or not end_node:
                continue

            start_top = start_node["labels"][0]
            end_top = end_node["labels"][0]
            target_type = self.relationship_type_map.get(rel.rel_type, rel.rel_type)
            rel_description = self._pick_relationship_description(rel)
            relation_name = self._pick_relation_name(rel)

            top_key = (start_top, end_top, target_type)
            if self.top_schema and top_key not in top_seen:
                raise TransformError(
                    f"Relationship '{start_top}-[{target_type}]->{end_top}' is not declared in top ontology."
                )
            if not self.top_schema and top_key not in top_seen:
                top_seen.add(top_key)
                top_relationships.append(
                    self._make_relationship(
                        rel_type=target_type,
                        description=rel_description or f"{start_top} {target_type} {end_top}",
                        start_uuid=top_index[start_top]["properties"]["uuid"],
                        start_name=start_top,
                        start_labels=[top_index[start_top]["labels"][0]],
                        end_uuid=top_index[end_top]["properties"]["uuid"],
                        end_name=end_top,
                        end_labels=[top_index[end_top]["labels"][0]],
                        relation_name=None,
                    )
                )

            if not relation_name and self.fill_missing_relation_name:
                relation_name = rel.rel_type

            business_key = (
                start_node["properties"]["uuid"],
                end_node["properties"]["uuid"],
                target_type,
                relation_name or "",
            )
            if business_key in business_seen and relation_name and self.dedupe_relation_name_suffix:
                duplicate_counters[business_key] += 1
                relation_name = f"{relation_name}#{duplicate_counters[business_key] + 1}"
                business_key = (
                    start_node["properties"]["uuid"],
                    end_node["properties"]["uuid"],
                    target_type,
                    relation_name,
                )

            if business_key in business_seen:
                continue

            business_seen.add(business_key)
            business_relationships.append(
                self._make_relationship(
                    rel_type=target_type,
                    description=rel_description or f"{start_node['properties']['name']} {target_type} {end_node['properties']['name']}",
                    start_uuid=start_node["properties"]["uuid"],
                    start_name=start_node["properties"]["name"],
                    start_labels=start_node["labels"],
                    end_uuid=end_node["properties"]["uuid"],
                    end_name=end_node["properties"]["name"],
                    end_labels=end_node["labels"],
                    relation_name=relation_name,
                )
            )

        return {
            "meta": {
                "format_version": "1.0",
                "exported_at": datetime.now(timezone.utc).isoformat(),
                "source": {
                    "ontology_base_id": "generated-from-neo4j",
                    "effective_version_id": self.version_id,
                    "ontology_base_name": self.ontology_name,
                    "origin": self.source_name,
                },
            },
            "ontology": {
                "top": {
                    "nodes": sorted(top_index.values(), key=lambda item: item["properties"]["name"]),
                    "relationships": top_relationships,
                },
                "business": {
                    "nodes": prepared_nodes,
                    "relationships": business_relationships,
                },
            },
            "cq": {"items": []},
        }

    def _dedupe_business_node_names(
        self,
        prepared_nodes: List[Dict[str, Any]],
        top_index: Dict[str, Dict[str, Any]],
    ) -> None:
        used_names = {item["properties"]["name"] for item in top_index.values()}

        for node in prepared_nodes:
            properties = node.get("properties") or {}
            original_name = str(properties.get("name") or "").strip()
            if not original_name:
                continue
            if original_name not in used_names:
                used_names.add(original_name)
                continue

            label = str((node.get("labels") or [""])[0] or "").strip()
            stable_id = str(properties.get("id") or "").strip()
            stable_uuid = str(properties.get("uuid") or "").strip()

            candidates = []
            if stable_id:
                candidates.append(f"{original_name} [{stable_id}]")
            if label:
                candidates.append(f"{original_name} ({label})")
            if label and stable_id:
                candidates.append(f"{original_name} ({label}:{stable_id})")
            if stable_uuid:
                candidates.append(f"{original_name} [{stable_uuid[:8]}]")

            for candidate in candidates:
                if candidate and candidate not in used_names:
                    properties["name"] = candidate
                    used_names.add(candidate)
                    break
            else:
                raise TransformError(f"Unable to dedupe node name: {original_name}")

    def _pick_primary_label(self, labels: Iterable[str]) -> str:
        filtered = [label for label in labels if label and label not in self.ignore_labels]
        if not filtered:
            raise TransformError("Node has no usable label after filtering")
        preferred = self.config.get("label_priority") or []
        for label in preferred:
            if label in filtered:
                return label
        return sorted(filtered)[0]

    def _resolve_kind(self, label: str) -> str:
        kind = (self.label_kind_map.get(label) or self.default_kind or "object").lower()
        if kind not in BUSINESS_KIND_TO_NODE_TYPE:
            raise TransformError(f"Unsupported kind '{kind}' for label '{label}'")
        return kind

    def _extract_or_make_uuid(self, properties: Dict[str, Any], element_id: str) -> str:
        raw_uuid = properties.get("uuid")
        if isinstance(raw_uuid, str) and raw_uuid.strip():
            return raw_uuid.strip()
        return self._stable_uuid(f"node:{element_id}")

    def _pick_name(self, properties: Dict[str, Any], label: str, element_id: str) -> str:
        for key in self.name_keys:
            value = normalize_value(properties.get(key))
            if value is not None and str(value).strip():
                return str(value).strip()
        return f"{label}-{element_id}"

    def _pick_description(self, properties: Dict[str, Any]) -> str:
        for key in self.desc_keys:
            value = normalize_value(properties.get(key))
            if value is not None and str(value).strip():
                return str(value).strip()
        return ""

    def _pick_relation_name(self, rel: SourceRelationship) -> Optional[str]:
        for key in self.rel_name_keys:
            value = normalize_value(rel.properties.get(key))
            if value is not None and str(value).strip():
                return str(value).strip()
        return None

    def _pick_relationship_description(self, rel: SourceRelationship) -> str:
        for key in ["description", "desc", "remark", "summary"]:
            value = normalize_value(rel.properties.get(key))
            if value is not None and str(value).strip():
                return str(value).strip()
        return self.relationship_description_map.get(rel.rel_type, "")

    def _top_description(self, top_name: str, business_kind: str) -> str:
        if business_kind == "process":
            return f"{top_name} 过程元类"
        if business_kind == "competency":
            return f"{top_name} 能力元类"
        return f"{top_name} 对象元类"

    def _stable_uuid(self, seed: str) -> str:
        return str(uuid5(NAMESPACE_URL, f"{self.uuid_namespace}/{seed}"))

    @staticmethod
    def _make_relationship(
        *,
        rel_type: str,
        description: str,
        start_uuid: str,
        start_name: str,
        start_labels: List[str],
        end_uuid: str,
        end_name: str,
        end_labels: List[str],
        relation_name: Optional[str],
    ) -> Dict[str, Any]:
        payload = {
            "uuid": str(uuid4()),
            "type": rel_type,
            "description": description,
            "start": {
                "labels": list(start_labels),
                "properties": {"uuid": start_uuid, "name": start_name},
            },
            "end": {
                "labels": list(end_labels),
                "properties": {"uuid": end_uuid, "name": end_name},
            },
        }
        if relation_name:
            payload["relation_name"] = relation_name
        return payload


def load_config(path: Optional[str]) -> Dict[str, Any]:
    if not path:
        return {}
    return load_json(path)


def load_top_schema(path: str, version_id: str, transformer: StudioImportTransformer) -> Dict[str, Any]:
    raw = load_json(path)

    if isinstance(raw.get("classes"), list):
        classes = raw.get("classes") or []
        relations = raw.get("relations") or []
        per_type_allowed = raw.get("per_type_allowed_node_properties") or {}
    elif isinstance(raw.get("classmate"), list):
        classes = []
        for item in raw.get("classmate") or []:
            class_name = item.get("name")
            classes.append(
                {
                    "name": class_name,
                    "description": item.get("description", ""),
                    "kind": item.get("kind") or item.get("class_kind"),
                    "properties": [
                        prop.get("property_key")
                        for prop in (item.get("business_ontology_properties_list") or [])
                        if isinstance(prop, dict) and isinstance(prop.get("property_key"), str)
                    ],
                }
            )
        relations = []
        class_name_by_alias = {}
        for item in raw.get("classmate") or []:
            class_name = str(item.get("name") or "").strip()
            class_id = str(item.get("id") or "").strip()
            if class_name:
                class_name_by_alias[class_name] = class_name
            if class_id:
                class_name_by_alias[class_id] = class_name
        for item in raw.get("relationships") or []:
            source = class_name_by_alias.get(str(item.get("source") or "").strip(), item.get("source"))
            target = class_name_by_alias.get(str(item.get("target") or "").strip(), item.get("target"))
            for relation_type in item.get("relationtype") or []:
                relations.append(
                    {
                        "source": source,
                        "target": target,
                        "type": relation_type,
                        "description": item.get("description", ""),
                    }
                )
        per_type_allowed = {
            str(item.get("name")): sorted(set(item.get("properties") or []))
            for item in classes
            if isinstance(item, dict) and item.get("name")
        }
    else:
        raise TransformError("Top ontology JSON must contain either 'classes' or legacy 'classmate'.")

    class_kind_by_name: Dict[str, str] = {}
    allowed_node_properties: Dict[str, set[str]] = {}
    top_index: Dict[str, Dict[str, Any]] = {}

    for item in classes:
        class_name = str(item.get("name") or "").strip()
        if not class_name:
            raise TransformError("Each top ontology class requires a non-empty 'name'.")
        explicit_kind = transformer.top_class_kind_map.get(class_name)
        business_kind = infer_top_kind(class_name, explicit_kind or item.get("kind"))
        top_label = BUSINESS_KIND_TO_TOP_LABEL[business_kind]
        top_node_type = TOP_LABEL_TO_NODE_TYPE[top_label]
        property_keys = sorted(
            key
            for key in set(per_type_allowed.get(class_name) or item.get("properties") or [])
            if key not in RESERVED_TOP_CUSTOM_PROPERTY_KEYS
        )
        class_kind_by_name[class_name] = business_kind
        allowed_node_properties[class_name] = set(property_keys)
        top_index[class_name] = {
            "labels": [top_label],
            "properties": {
                "uuid": transformer._stable_uuid(f"top:{class_name}"),
                "name": class_name,
                "node_type": top_node_type,
                "description": str(item.get("description") or transformer._top_description(class_name, business_kind)),
                "custom_properties": [{"attribute": key} for key in property_keys],
                "version_id": version_id,
            },
        }

    allowed_relationships: set[Tuple[str, str, str]] = set()
    top_relationships: List[Dict[str, Any]] = []
    for relation in relations:
        source_id = str(relation.get("source") or "").strip()
        target_id = str(relation.get("target") or "").strip()
        relation_type = str(relation.get("type") or "").strip()
        if not source_id or not target_id or not relation_type:
            raise TransformError("Each top ontology relation requires non-empty source, target, and type.")
        source_name = source_id
        target_name = target_id
        if source_name not in top_index or target_name not in top_index:
            raise TransformError(
                f"Top ontology relation '{source_name}-[{relation_type}]->{target_name}' references undeclared class."
            )
        relation_key = (source_name, target_name, relation_type)
        if relation_key in allowed_relationships:
            continue
        allowed_relationships.add(relation_key)
        top_relationships.append(
            transformer._make_relationship(
                rel_type=relation_type,
                description=str(relation.get("description") or f"{source_name} {relation_type} {target_name}"),
                start_uuid=top_index[source_name]["properties"]["uuid"],
                start_name=source_name,
                start_labels=[top_index[source_name]["labels"][0]],
                end_uuid=top_index[target_name]["properties"]["uuid"],
                end_name=target_name,
                end_labels=[top_index[target_name]["labels"][0]],
                relation_name=None,
            )
        )

    return {
        "top_index": top_index,
        "top_relationships": top_relationships,
        "allowed_relationships": allowed_relationships,
        "class_kind_by_name": class_kind_by_name,
        "allowed_node_properties": allowed_node_properties,
    }


def fetch_graph(uri: str, user: str, password: str, database: str) -> Tuple[List[SourceNode], List[SourceRelationship]]:
    driver = GraphDatabase.driver(uri, auth=(user, password))
    try:
        with driver.session(database=database) as session:
            node_rows = list(
                session.run(
                    "MATCH (n) RETURN elementId(n) AS element_id, labels(n) AS labels, properties(n) AS props"
                )
            )
            rel_rows = list(
                session.run(
                    "MATCH (a)-[r]->(b) RETURN elementId(a) AS start_element_id, elementId(b) AS end_element_id, type(r) AS rel_type, properties(r) AS props"
                )
            )
    finally:
        driver.close()

    nodes = [
        SourceNode(
            element_id=row["element_id"],
            labels=list(row["labels"] or []),
            properties=normalize_value(dict(row["props"] or {})),
        )
        for row in node_rows
    ]
    relationships = [
        SourceRelationship(
            start_element_id=row["start_element_id"],
            end_element_id=row["end_element_id"],
            rel_type=str(row["rel_type"]),
            properties=normalize_value(dict(row["props"] or {})),
        )
        for row in rel_rows
    ]
    return nodes, relationships


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export Neo4j graph to OntologyStudio import JSON")
    parser.add_argument("--top-json", help="Authoritative top ontology JSON path used to build ontology.top")
    parser.add_argument("--uri", required=True, help="Neo4j bolt URI, e.g. bolt://localhost:7687")
    parser.add_argument("--user", required=True, help="Neo4j username")
    parser.add_argument("--password", required=True, help="Neo4j password")
    parser.add_argument("--database", default="neo4j", help="Neo4j database name")
    parser.add_argument("--config", help="JSON config path for label/type overrides")
    parser.add_argument("--output", required=True, help="Output JSON file path")
    parser.add_argument("--version-id", default="imported", help="Placeholder version_id written into export package")
    parser.add_argument("--ontology-name", default="GeneratedOntology", help="Ontology name written into meta.source")
    parser.add_argument("--source-name", default="neo4j", help="Origin label written into meta.source.origin")
    parser.add_argument("--pretty", action="store_true", help="Pretty-print output JSON")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = load_config(args.config)
    transformer = StudioImportTransformer(
        config=config,
        version_id=args.version_id,
        ontology_name=args.ontology_name,
        source_name=args.source_name,
    )
    if args.top_json:
        transformer.top_schema = load_top_schema(args.top_json, args.version_id, transformer)
    nodes, relationships = fetch_graph(args.uri, args.user, args.password, args.database)
    package = transformer.transform(nodes, relationships)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as fh:
        json.dump(package, fh, ensure_ascii=False, indent=2 if args.pretty else None)
    print(
        json.dumps(
            {
                "output": str(output_path),
                "top_nodes": len(package["ontology"]["top"]["nodes"]),
                "top_relationships": len(package["ontology"]["top"]["relationships"]),
                "business_nodes": len(package["ontology"]["business"]["nodes"]),
                "business_relationships": len(package["ontology"]["business"]["relationships"]),
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
