#!/usr/bin/env python3
"""Run positive and negative integration tests for Neo4j business ontology validation."""

from __future__ import annotations

import json
import socket
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOP = ROOT / "templates/top-ontology/ai-dev-top-ontology-template.json"
VALIDATOR = ROOT / "scripts/validate_neo4j_business_ontology.py"
CONTAINER_NAME = "ontology-builder-validator-test"
NEO4J_IMAGE = "neo4j:2026.01.3-enterprise"
NEO4J_USER = "neo4j"
NEO4J_PASSWORD = "testpass123"


@dataclass
class CaseResult:
    name: str
    returncode: int
    status: str
    delivery_ready: bool
    error_codes: list[str]
    report_json: str
    report_md: str


def run(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, check=check, text=True, capture_output=True)


def free_port() -> int:
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def start_container(bolt_port: int, http_port: int) -> None:
    subprocess.run(
        ["docker", "rm", "-f", CONTAINER_NAME],
        check=False,
        text=True,
        capture_output=True,
    )
    run(
        [
            "docker",
            "run",
            "-d",
            "--name",
            CONTAINER_NAME,
            "-e",
            f"NEO4J_AUTH={NEO4J_USER}/{NEO4J_PASSWORD}",
            "-e",
            "NEO4J_ACCEPT_LICENSE_AGREEMENT=yes",
            "-p",
            f"{bolt_port}:7687",
            "-p",
            f"{http_port}:7474",
            NEO4J_IMAGE,
        ]
    )
    for _ in range(90):
        probe = subprocess.run(
            [
                "docker",
                "exec",
                CONTAINER_NAME,
                "cypher-shell",
                "-u",
                NEO4J_USER,
                "-p",
                NEO4J_PASSWORD,
                "RETURN 1 AS ok;",
            ],
            check=False,
            text=True,
            capture_output=True,
        )
        if probe.returncode == 0 and "1" in probe.stdout:
            return
        time.sleep(2)
    logs = subprocess.run(
        ["docker", "logs", CONTAINER_NAME],
        check=False,
        text=True,
        capture_output=True,
    )
    raise SystemExit(f"Neo4j did not become ready.\n{logs.stdout}\n{logs.stderr}")


def stop_container() -> None:
    subprocess.run(
        ["docker", "rm", "-f", CONTAINER_NAME],
        check=False,
        text=True,
        capture_output=True,
    )


def cypher(query: str) -> str:
    return run(
        [
            "docker",
            "exec",
            CONTAINER_NAME,
            "cypher-shell",
            "-u",
            NEO4J_USER,
            "-p",
            NEO4J_PASSWORD,
            query,
        ]
    ).stdout


def reset_db() -> None:
    cypher("MATCH (n) DETACH DELETE n;")


def run_validator(name: str, uri: str, report_dir: Path) -> CaseResult:
    report_json = report_dir / f"{name}.json"
    report_md = report_dir / f"{name}.md"
    result = subprocess.run(
        [
            "python3",
            str(VALIDATOR),
            "--top",
            str(TOP),
            "--uri",
            uri,
            "--user",
            NEO4J_USER,
            "--password",
            NEO4J_PASSWORD,
            "--database",
            "neo4j",
            "--report-json",
            str(report_json),
            "--report-md",
            str(report_md),
            "--process-name",
            name,
            "--sample-limit",
            "50",
        ],
        check=False,
        text=True,
        capture_output=True,
    )
    payload = json.loads(report_json.read_text(encoding="utf-8"))
    return CaseResult(
        name=name,
        returncode=result.returncode,
        status=payload["summary"]["status"],
        delivery_ready=payload["summary"]["delivery_ready"],
        error_codes=[item["code"] for item in payload["errors"]],
        report_json=str(report_json),
        report_md=str(report_md),
    )


def main() -> int:
    bolt_port = free_port()
    http_port = free_port()
    uri = f"bolt://127.0.0.1:{bolt_port}"
    report_dir = Path(tempfile.mkdtemp(prefix="ontology-builder-neo4j-test-"))

    cases: list[CaseResult] = []
    try:
        start_container(bolt_port, http_port)

        reset_db()
        cypher(
            """
            CREATE (s:system {name:'WMS', description:'Warehouse system', content:'System boundary'})
            CREATE (m:module {name:'Inbound Module', description:'Inbound module', content:'Handles inbound'})
            CREATE (p:business_process {name:'Receive Goods', description:'Inbound receiving', content:'Receive and inspect goods'})
            CREATE (o:business_object {name:'Inbound Order', description:'Inbound order object', content:'Tracks inbound order'})
            CREATE (r:rule {name:'Receive Rule', description:'Receiving rule', content:'Must inspect'})
            CREATE (a:source_artifact {name:'ASN', description:'Advance shipment notice', content:'Inbound document'})
            CREATE (st:state {name:'Received', description:'Received state', content:'Goods received'})
            CREATE (m)-[:action]->(p)
            CREATE (p)-[:action]->(o)
            CREATE (p)-[:dependency]->(r)
            CREATE (p)-[:action]->(a)
            CREATE (o)-[:ownership]->(st)
            CREATE (o)-[:mapping]->(a)
            CREATE (o)-[:dependency]->(r)
            CREATE (o)-[:composition {relation_name:'contains item'}]->(:business_object {name:'Inbound Item', description:'Inbound item object', content:'Tracks item lines'});
            """
        )
        cases.append(run_validator("positive_valid_graph", uri, report_dir))

        reset_db()
        cypher(
            """
            CREATE (:system {name:'WMS', description:'Warehouse system', content:'System boundary'});
            CREATE (:rogue_label {name:'Bad Node', description:'Bad', content:'Bad'});
            """
        )
        cases.append(run_validator("invalid_label", uri, report_dir))

        reset_db()
        cypher(
            """
            CREATE (:system:module {name:'Dual Node', description:'Dual', content:'Dual'});
            """
        )
        cases.append(run_validator("ambiguous_label", uri, report_dir))

        reset_db()
        cypher(
            """
            CREATE ({name:'No Label', description:'None', content:'None'});
            """
        )
        cases.append(run_validator("missing_label", uri, report_dir))

        reset_db()
        cypher(
            """
            CREATE (:business_object {name:'Object A', description:'desc', extra_prop:'boom'});
            """
        )
        cases.append(run_validator("node_property_violations", uri, report_dir))

        reset_db()
        cypher(
            """
            CREATE (:business_object {name:'Object With UUID', description:'desc', content:'ok', uuid:'boom'});
            """
        )
        cases.append(run_validator("node_uuid_not_whitelisted", uri, report_dir))

        reset_db()
        cypher(
            """
            CREATE (p:business_process {name:'Receive Goods', description:'Inbound receiving', content:'Receive and inspect goods'})
            CREATE (o:business_object {name:'Inbound Order', description:'Inbound order object', content:'Tracks inbound order'})
            CREATE (p)-[:invalid_type]->(o)
            CREATE (o)-[:action]->(p);
            """
        )
        cases.append(run_validator("relationship_type_and_direction", uri, report_dir))

        reset_db()
        cypher(
            """
            CREATE (o1:business_object {name:'Inbound Order', description:'Inbound order object', content:'Tracks inbound order'})
            CREATE (o2:business_object {name:'Inbound Item', description:'Inbound item object', content:'Tracks inbound item'})
            CREATE (o1)-[:composition]->(o2);
            """
        )
        cases.append(run_validator("missing_relation_property", uri, report_dir))

        reset_db()
        cypher(
            """
            CREATE (o1:business_object {name:'Inbound Order', description:'Inbound order object', content:'Tracks inbound order'})
            CREATE (o2:business_object {name:'Inbound Item', description:'Inbound item object', content:'Tracks inbound item'})
            CREATE (o1)-[:composition {relation_name:'contains', extra_prop:'boom'}]->(o2);
            """
        )
        cases.append(run_validator("unexpected_relation_property", uri, report_dir))

        reset_db()
        cypher(
            """
            CREATE (o1:business_object {name:'Inbound Order', description:'Inbound order object', content:'Tracks inbound order'})
            CREATE (o2:business_object {name:'Inbound Item', description:'Inbound item object', content:'Tracks inbound item'})
            CREATE (o1)-[:composition {relation_name:'contains', uuid:'boom'}]->(o2);
            """
        )
        cases.append(run_validator("relationship_uuid_not_whitelisted", uri, report_dir))

        reset_db()
        cypher(
            """
            CREATE (:TopObject {name:'Top Object', description:'schema', content:'schema content'});
            """
        )
        cases.append(run_validator("forbidden_schema_label", uri, report_dir))
    finally:
        stop_container()

    expected = {
        "positive_valid_graph": {"returncode": 0, "status": "pass", "errors": []},
        "invalid_label": {"returncode": 1, "status": "fail", "errors": ["invalid_node_label"]},
        "ambiguous_label": {"returncode": 1, "status": "fail", "errors": ["ambiguous_node_label"]},
        "missing_label": {"returncode": 1, "status": "fail", "errors": ["missing_node_label"]},
        "node_property_violations": {
            "returncode": 1,
            "status": "fail",
            "errors": [
                "missing_required_node_properties",
                "unexpected_node_properties",
            ],
        },
        "node_uuid_not_whitelisted": {
            "returncode": 1,
            "status": "fail",
            "errors": ["unexpected_node_properties"],
        },
        "relationship_type_and_direction": {
            "returncode": 1,
            "status": "fail",
            "errors": [
                "invalid_relationship_type",
                "invalid_relationship_direction",
            ],
        },
        "missing_relation_property": {
            "returncode": 1,
            "status": "fail",
            "errors": ["missing_required_relationship_properties"],
        },
        "unexpected_relation_property": {
            "returncode": 1,
            "status": "fail",
            "errors": ["unexpected_relationship_properties"],
        },
        "relationship_uuid_not_whitelisted": {
            "returncode": 1,
            "status": "fail",
            "errors": ["unexpected_relationship_properties"],
        },
        "forbidden_schema_label": {
            "returncode": 1,
            "status": "fail",
            "errors": [
                "invalid_node_label",
                "forbidden_schema_node",
            ],
        },
    }

    failures: list[str] = []
    for case in cases:
        exp = expected[case.name]
        if case.returncode != exp["returncode"]:
            failures.append(
                f"{case.name}: expected returncode {exp['returncode']}, got {case.returncode}"
            )
        if case.status != exp["status"]:
            failures.append(f"{case.name}: expected status {exp['status']}, got {case.status}")
        missing = [code for code in exp["errors"] if code not in case.error_codes]
        if missing:
            failures.append(f"{case.name}: missing expected errors {missing}")

    summary = {
        "report_dir": str(report_dir),
        "cases": [
            {
                "case": case.name,
                "returncode": case.returncode,
                "status": case.status,
                "delivery_ready": case.delivery_ready,
                "error_codes": case.error_codes,
                "report_json": case.report_json,
                "report_md": case.report_md,
            }
            for case in cases
        ],
        "failures": failures,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
