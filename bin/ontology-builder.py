#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path
from typing import Any


DEFAULT_STUDIO_BASE_URL = "https://ontology-studio.item.com"
BUILDER_API_PATH = "/api/v1/ontology-builder"
DEFAULT_NEO4J_IMAGE = "neo4j:2026.02.2"
DEFAULT_NEO4J_USER = "neo4j"
DEFAULT_NEO4J_PASSWORD = "ontologyBuilder"
NATIVE_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = NATIVE_ROOT / "scripts"


class HelpFormatter(argparse.ArgumentDefaultsHelpFormatter, argparse.RawDescriptionHelpFormatter):
    pass


def _base_url(name: str, fallback: str | None = None, override: str | None = None) -> str:
    value = override or os.environ.get(name) or fallback or DEFAULT_STUDIO_BASE_URL
    return value.strip().rstrip("/")


def web_base_url(args: argparse.Namespace | None = None) -> str:
    return _base_url("ONTOLOGY_STUDIO_WEB_BASE_URL", override=getattr(args, "web_base_url", None))


def api_base_url(args: argparse.Namespace | None = None) -> str:
    return _base_url("ONTOLOGY_STUDIO_API_BASE_URL", web_base_url(args), getattr(args, "api_base_url", None))


def builder_api_url(args: argparse.Namespace | None = None) -> str:
    return f"{api_base_url(args)}{BUILDER_API_PATH}"


def client_code(args: argparse.Namespace | None = None) -> str:
    return (os.environ.get("ONTOLOGY_STUDIO_CLIENT_CODE") or "").strip()


def print_json(payload: dict[str, Any]) -> int:
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if payload.get("ok") else 1


def unwrap_response(payload: dict[str, Any]) -> object:
    if isinstance(payload, dict) and "data" in payload:
        return payload["data"]
    return payload


def request_json(args: argparse.Namespace, path: str) -> object:
    code = client_code(args)
    if not code:
        raise RuntimeError("Missing client code. Set ONTOLOGY_STUDIO_CLIENT_CODE in the current command environment.")
    url = f"{builder_api_url(args)}{path}"
    request = urllib.request.Request(url, headers={"X-Ontology-Studio-Client-Code": code})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            raw = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code}: {detail}") from exc
    return unwrap_response(json.loads(raw))


def script_path(name: str) -> Path:
    path = (SCRIPTS_DIR / name).resolve()
    if not path.is_file() or SCRIPTS_DIR.resolve() not in path.parents:
        raise RuntimeError(f"Local script not found: {name}")
    return path


def add_optional(command: list[str], flag: str, value: Any) -> None:
    if value is None or value == "":
        return
    command.extend([flag, str(value)])


def add_repeated(command: list[str], flag: str, values: list[str] | None) -> None:
    for value in values or []:
        command.extend([flag, str(value)])


def load_markdown_state(path: str | Path) -> dict[str, str]:
    state_path = Path(path)
    if not state_path.is_file():
        return {}

    values: dict[str, str] = {}
    for raw_line in state_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if line.startswith("- "):
            line = line[2:].strip()
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip().strip("`")
        if key and value:
            values[key] = value
    return values


def update_markdown_state(path: str | Path, values: dict[str, str]) -> None:
    state_path = Path(path)
    state_path.parent.mkdir(parents=True, exist_ok=True)
    normalized = {key: str(value) for key, value in values.items() if value is not None}

    if not state_path.is_file():
        lines = ["# State", "", "## Neo4j"]
        lines.extend(f"- {key}: {value}" for key, value in normalized.items())
        state_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return

    lines = state_path.read_text(encoding="utf-8").splitlines()
    seen: set[str] = set()
    updated: list[str] = []
    for line in lines:
        stripped = line.strip()
        candidate = stripped[2:].strip() if stripped.startswith("- ") else ""
        if ":" in candidate:
            key = candidate.split(":", 1)[0].strip()
            if key in normalized:
                updated.append(f"- {key}: {normalized[key]}")
                seen.add(key)
                continue
        updated.append(line)

    missing = [key for key in normalized if key not in seen]
    if missing:
        insert_at = None
        for index, line in enumerate(updated):
            if line.strip() == "## Neo4j":
                insert_at = index + 1
                while insert_at < len(updated) and not updated[insert_at].startswith("## "):
                    insert_at += 1
                break
        new_lines = [f"- {key}: {normalized[key]}" for key in missing]
        if insert_at is None:
            if updated and updated[-1].strip():
                updated.append("")
            updated.extend(["## Neo4j", *new_lines])
        else:
            updated[insert_at:insert_at] = new_lines

    state_path.write_text("\n".join(updated).rstrip() + "\n", encoding="utf-8")


def run_script(script_name: str, script_args: list[str], env_extra: dict[str, str] | None = None) -> int:
    command = [sys.executable, str(script_path(script_name)), *script_args]
    env = os.environ.copy()
    if env_extra:
        env.update(env_extra)
    completed = subprocess.run(command, check=False, env=env)
    return int(completed.returncode)


def run_json_script(
    script_name: str,
    script_args: list[str],
    env_extra: dict[str, str] | None = None,
) -> tuple[int, dict[str, Any]]:
    command = [sys.executable, str(script_path(script_name)), *script_args]
    env = os.environ.copy()
    if env_extra:
        env.update(env_extra)
    completed = subprocess.run(command, check=False, env=env, text=True, capture_output=True)
    stdout = (completed.stdout or "").strip()
    stderr = (completed.stderr or "").strip()
    try:
        payload = json.loads(stdout) if stdout else {}
    except json.JSONDecodeError:
        payload = {"ok": False, "error": "Child command did not return JSON.", "stdout": stdout}
    if stderr and not payload.get("stderr"):
        payload["stderr"] = stderr
    return int(completed.returncode), payload


def require_client_code(args: argparse.Namespace) -> str:
    code = client_code(args)
    if not code:
        raise RuntimeError("Missing client code. Set ONTOLOGY_STUDIO_CLIENT_CODE.")
    return code


def cmd_auth_status(args: argparse.Namespace) -> int:
    code_set = bool(client_code(args))
    if not code_set:
        return print_json(
            {
                "ok": False,
                "client_code_set": False,
                "client_code_url": f"{web_base_url(args)}/client-code",
                "message": "Set ONTOLOGY_STUDIO_CLIENT_CODE in the current command environment.",
            }
        )
    try:
        session = request_json(args, "/session")
    except Exception as exc:
        return print_json({"ok": False, "client_code_set": True, "error": str(exc)})
    return print_json({"ok": True, "client_code_set": True, "session": session})


def cmd_auth_code_url(args: argparse.Namespace) -> int:
    url = f"{web_base_url(args)}/client-code"
    try:
        opened = webbrowser.open(url, new=2)
    except Exception as exc:
        return print_json({"ok": True, "client_code_url": url, "opened": False, "open_error": str(exc)})
    return print_json({"ok": True, "client_code_url": url, "opened": bool(opened)})


def cmd_prompt_get(args: argparse.Namespace) -> int:
    try:
        prompt = request_json(args, f"/prompts/{urllib.parse.quote(args.name)}")
    except Exception as exc:
        return print_json({"ok": False, "error": str(exc)})
    if args.json:
        return print_json({"ok": True, "prompt": prompt})
    if isinstance(prompt, dict) and "content" in prompt:
        print(prompt["content"])
        return 0
    print(json.dumps(prompt, ensure_ascii=False, indent=2))
    return 0


def cmd_resource_get(args: argparse.Namespace) -> int:
    try:
        resource = request_json(args, f"/resources/{urllib.parse.quote(args.key, safe='')}")
    except Exception as exc:
        return print_json({"ok": False, "error": str(exc)})
    if args.json:
        return print_json({"ok": True, "resource": resource})
    if isinstance(resource, dict) and "content" in resource:
        print(resource["content"])
        return 0
    print(json.dumps(resource, ensure_ascii=False, indent=2))
    return 0


def cmd_top_compile(args: argparse.Namespace) -> int:
    return run_script("compile_top_constraints.py", ["--top", args.top, "--out", args.out])


def cmd_top_validate(args: argparse.Namespace) -> int:
    command = ["--top", args.top]
    add_optional(command, "--report-json", args.report_json)
    return run_script("validate_top_ontology.py", command)


def cmd_top_render_review(args: argparse.Namespace) -> int:
    return run_script("render_top_ontology_review.py", ["--top", args.top, "--out", args.out])


def cmd_business_validate_file(args: argparse.Namespace) -> int:
    command = ["--top", args.top, "--business", args.business]
    add_optional(command, "--report-json", args.report_json)
    add_optional(command, "--report-md", args.report_md)
    add_optional(command, "--process-name", args.process_name)
    return run_script("validate_business_ontology.py", command)


def cmd_neo4j_validate(args: argparse.Namespace) -> int:
    command = ["--top", args.top, "--uri", args.uri, "--user", args.user, "--password", args.password, "--database", args.database]
    add_optional(command, "--report-json", args.report_json)
    add_optional(command, "--report-md", args.report_md)
    add_optional(command, "--process-name", args.process_name)
    add_optional(command, "--sample-limit", args.sample_limit)
    return run_script("validate_neo4j_business_ontology.py", command)


def _safe_workdir_slug(path: Path) -> str:
    slug = re.sub(r"[^A-Za-z0-9_.-]+", "-", path.name.strip()).strip("-._")
    return slug or "workdir"


def _default_neo4j_container_name() -> str:
    return f"ontology-builder-neo4j-{_safe_workdir_slug(Path.cwd())}"


def _run_capture(command: list[str], timeout: int = 30) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, check=False, text=True, capture_output=True, timeout=timeout)


def _docker_executable() -> str | None:
    return shutil.which("docker")


def _docker_ready() -> tuple[bool, str | None]:
    docker = _docker_executable()
    if not docker:
        return False, "Docker CLI is not installed or not available in PATH."
    completed = _run_capture([docker, "info"], timeout=15)
    if completed.returncode != 0:
        return False, (completed.stderr or completed.stdout).strip() or "Docker daemon is not available."
    return True, None


def _docker_image_exists(image: str) -> bool:
    docker = _docker_executable()
    if not docker:
        return False
    return _run_capture([docker, "image", "inspect", image], timeout=15).returncode == 0


def _docker_inspect_container(name: str) -> dict[str, Any] | None:
    docker = _docker_executable()
    if not docker:
        return None
    completed = _run_capture([docker, "inspect", name], timeout=15)
    if completed.returncode != 0:
        return None
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, list) or not payload:
        return None
    return payload[0] if isinstance(payload[0], dict) else None


def _container_env(inspect_payload: dict[str, Any]) -> dict[str, str]:
    items = ((inspect_payload.get("Config") or {}).get("Env") or [])
    result: dict[str, str] = {}
    for item in items:
        if isinstance(item, str) and "=" in item:
            key, value = item.split("=", 1)
            result[key] = value
    return result


def _mapped_port(name: str, container_port: str) -> str:
    docker = _docker_executable()
    if not docker:
        return ""
    completed = _run_capture([docker, "port", name, container_port], timeout=15)
    if completed.returncode != 0:
        return ""
    for raw in completed.stdout.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("0.0.0.0:") or line.startswith("127.0.0.1:"):
            return line.rsplit(":", 1)[-1]
    for raw in completed.stdout.splitlines():
        line = raw.strip()
        if line:
            return line.rsplit(":", 1)[-1]
    return ""


def _neo4j_runtime_payload(name: str, image: str, state_file: str | None = None) -> dict[str, Any]:
    inspect_payload = _docker_inspect_container(name)
    if not inspect_payload:
        return {
            "ok": True,
            "running": False,
            "container": name,
            "image": image,
            "exists": False,
            **({"state_file": state_file} if state_file else {}),
        }
    state = inspect_payload.get("State") or {}
    env = _container_env(inspect_payload)
    auth = env.get("NEO4J_AUTH", "")
    username = DEFAULT_NEO4J_USER
    password = ""
    if "/" in auth and not auth.endswith("/none"):
        username, password = auth.split("/", 1)
    http_port = _mapped_port(name, "7474/tcp")
    bolt_port = _mapped_port(name, "7687/tcp")
    browser_url = f"http://localhost:{http_port}/browser/" if http_port else ""
    bolt_uri = f"bolt://localhost:{bolt_port}" if bolt_port else ""
    return {
        "ok": True,
        "running": bool(state.get("Running")),
        "container": name,
        "image": (inspect_payload.get("Config") or {}).get("Image") or image,
        "exists": True,
        "status": state.get("Status"),
        "browser_url": browser_url,
        "bolt_uri": bolt_uri,
        "username": username,
        "password": password,
        "database": "neo4j",
        **({"state_file": state_file} if state_file else {}),
    }


def _wait_for_http(url: str, seconds: int) -> bool:
    if not url or seconds <= 0:
        return False
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2):
                return True
        except urllib.error.HTTPError:
            return True
        except Exception:
            time.sleep(1)
    return False


def cmd_neo4j_start(args: argparse.Namespace) -> int:
    name = args.name or _default_neo4j_container_name()
    image = args.image
    password = args.password
    ready, error = _docker_ready()
    if not ready:
        return print_json({"ok": False, "error": error, "action_required": "Install and start Docker, then retry."})
    if not _docker_image_exists(image):
        return print_json(
            {
                "ok": False,
                "error": f"Docker image not found: {image}",
                "action_required": f"Run: docker pull {image}",
            }
        )

    docker = _docker_executable()
    assert docker is not None
    inspect_payload = _docker_inspect_container(name)
    created = False
    started = False
    if inspect_payload:
        if not bool((inspect_payload.get("State") or {}).get("Running")):
            completed = _run_capture([docker, "start", name], timeout=30)
            if completed.returncode != 0:
                return print_json({"ok": False, "error": (completed.stderr or completed.stdout).strip()})
            started = True
    else:
        completed = _run_capture(
            [
                docker,
                "run",
                "-d",
                "--name",
                name,
                "-e",
                f"NEO4J_AUTH={DEFAULT_NEO4J_USER}/{password}",
                "-P",
                image,
            ],
            timeout=60,
        )
        if completed.returncode != 0:
            return print_json({"ok": False, "error": (completed.stderr or completed.stdout).strip()})
        created = True
        started = True

    payload = _neo4j_runtime_payload(name, image, args.state_file)
    ready_http = _wait_for_http(payload.get("browser_url", ""), args.wait_seconds)
    payload.update(
        {
            "created": created,
            "started": started,
            "ready": ready_http or bool(payload.get("running")),
        }
    )
    if payload.get("running") and not args.no_state:
        update_markdown_state(
            args.state_file,
            {
                "availability_status": "running",
                "browser_url": payload.get("browser_url", ""),
                "bolt_uri": payload.get("bolt_uri", ""),
                "username": payload.get("username", DEFAULT_NEO4J_USER),
                "password": payload.get("password", password),
                "database": "neo4j",
                "environment_note": f"container={name}, image={payload.get('image')}",
            },
        )
    return print_json(payload)


def cmd_neo4j_status(args: argparse.Namespace) -> int:
    name = args.name or _default_neo4j_container_name()
    return print_json(_neo4j_runtime_payload(name, args.image, args.state_file))


def cmd_neo4j_stop(args: argparse.Namespace) -> int:
    name = args.name or _default_neo4j_container_name()
    ready, error = _docker_ready()
    if not ready:
        return print_json({"ok": False, "error": error})
    docker = _docker_executable()
    assert docker is not None
    if not _docker_inspect_container(name):
        return print_json({"ok": True, "running": False, "container": name, "exists": False})
    completed = _run_capture([docker, "stop", name], timeout=max(15, args.timeout))
    if completed.returncode != 0:
        return print_json({"ok": False, "error": (completed.stderr or completed.stdout).strip(), "container": name})
    if not args.no_state:
        update_markdown_state(args.state_file, {"availability_status": "stopped"})
    return print_json({"ok": True, "running": False, "container": name, "stopped": True, "state_file": args.state_file})


def cmd_neo4j_preview_query(args: argparse.Namespace) -> int:
    command = ["--top", args.top, "--intent", args.intent, "--limit", str(args.limit)]
    add_optional(command, "--business", args.business)
    return run_script("generate_neo4j_preview_query.py", command)


def cmd_neo4j_preview_browser(args: argparse.Namespace) -> int:
    state = load_markdown_state(args.state_file)
    browser_url = args.browser_url or state.get("browser_url")
    cypher = args.cypher or state.get("recommended_query")
    if not browser_url or not cypher:
        return print_json(
            {
                "ok": False,
                "error": "Missing Neo4j Browser preview input.",
                "required": {
                    "browser_url": "Pass --browser-url or set browser_url in ontology-work/state/state.md.",
                    "cypher": "Pass --cypher or set recommended_query in ontology-work/state/state.md.",
                },
                "state_file": args.state_file,
            }
        )

    command = ["--browser-url", browser_url, "--cypher", cypher]
    add_optional(command, "--bolt-uri", args.bolt_uri or state.get("bolt_uri"))
    add_optional(command, "--username", args.username or state.get("username"))
    add_optional(command, "--password", args.password or state.get("password"))
    if args.headless:
        command.append("--headless")
    return run_script("preview_neo4j_browser.py", command)


def cmd_neo4j_export(args: argparse.Namespace) -> int:
    command = [
        "--top-json",
        args.top_json,
        "--uri",
        args.uri,
        "--user",
        args.user,
        "--password",
        args.password,
        "--database",
        args.database,
        "--output",
        args.output,
        "--version-id",
        args.version_id,
        "--ontology-name",
        args.ontology_name,
        "--source-name",
        args.source_name,
    ]
    add_optional(command, "--config", args.config)
    if args.pretty:
        command.append("--pretty")
    if args.strict:
        command.append("--strict")
    return run_script("neo4j_to_studio_import.py", command)


def cmd_runtime_check(args: argparse.Namespace) -> int:
    return run_script("check_runtime_environment.py", ["--scope", args.scope])


def cmd_sync_plan_import(args: argparse.Namespace) -> int:
    command = ["--import-file", args.import_file]
    if args.skip_hash:
        command.append("--skip-hash")
    return run_script("plan_studio_sync.py", command)


def cmd_sync_import(args: argparse.Namespace) -> int:
    code = require_client_code(args)
    command = [
        "--api-base-url",
        api_base_url(args),
        "--web-base-url",
        web_base_url(args),
        "--import-file",
        args.import_file,
        "--state-file",
        args.state_file,
        "--timeout-seconds",
        str(args.timeout_seconds),
        "--poll-interval",
        str(args.poll_interval),
    ]
    if args.wait:
        command.append("--wait")
    return run_script("import_ontology_to_studio.py", command, {"ONTOLOGY_STUDIO_CLIENT_CODE": code})


def cmd_resource_upload_plan(args: argparse.Namespace) -> int:
    command = ["--state-file", args.state_file, "--workdir", args.workdir]
    add_repeated(command, "--path", args.paths)
    return run_script("plan_resource_upload.py", command)


def cmd_resource_upload(args: argparse.Namespace) -> int:
    code = require_client_code(args)
    command = [
        "--api-base-url",
        api_base_url(args),
        "--state-file",
        args.state_file,
        "--workdir",
        args.workdir,
    ]
    add_repeated(command, "--path", args.paths)
    if args.force_upload:
        command.append("--force-upload")
    return run_script("upload_resources_to_studio.py", command, {"ONTOLOGY_STUDIO_CLIENT_CODE": code})


def cmd_resource_bind(args: argparse.Namespace) -> int:
    code = require_client_code(args)
    command = [
        "--api-base-url",
        api_base_url(args),
        "--state-file",
        args.state_file,
    ]
    add_optional(command, "--ontology-base-id", args.ontology_base_id)
    return run_script("bind_resources_to_studio.py", command, {"ONTOLOGY_STUDIO_CLIENT_CODE": code})


def cmd_resource_status(args: argparse.Namespace) -> int:
    code = require_client_code(args)
    command = [
        "--api-base-url",
        api_base_url(args),
        "--state-file",
        args.state_file,
    ]
    add_optional(command, "--ontology-base-id", args.ontology_base_id)
    return run_script("resource_binding_status.py", command, {"ONTOLOGY_STUDIO_CLIENT_CODE": code})


def cmd_resource_apply(args: argparse.Namespace) -> int:
    code = require_client_code(args)
    upload_payload: dict[str, Any] | None = None
    if args.paths:
        upload_command = [
            "--api-base-url",
            api_base_url(args),
            "--state-file",
            args.state_file,
            "--workdir",
            args.workdir,
        ]
        add_repeated(upload_command, "--path", args.paths)
        if args.force_upload:
            upload_command.append("--force-upload")
        upload_code, upload_payload = run_json_script(
            "upload_resources_to_studio.py",
            upload_command,
            {"ONTOLOGY_STUDIO_CLIENT_CODE": code},
        )
        if upload_code != 0 or not upload_payload.get("ok"):
            return print_json(
                {
                    "ok": False,
                    "stage": "upload",
                    "error": upload_payload.get("error") or "Resource upload failed.",
                    "detail": upload_payload,
                }
            )

    bind_command = [
        "--api-base-url",
        api_base_url(args),
        "--state-file",
        args.state_file,
    ]
    add_optional(bind_command, "--ontology-base-id", args.ontology_base_id)
    bind_code, bind_payload = run_json_script(
        "bind_resources_to_studio.py",
        bind_command,
        {"ONTOLOGY_STUDIO_CLIENT_CODE": code},
    )
    if bind_code != 0 or not bind_payload.get("ok"):
        return print_json(
            {
                "ok": False,
                "stage": "bind",
                "upload": (upload_payload or {}).get("result") if upload_payload else {"status": "not_requested"},
                "error": bind_payload.get("error") or "Resource binding failed.",
                "detail": bind_payload,
            }
        )
    upload_result = (upload_payload or {}).get("result") if upload_payload else {"status": "not_requested"}
    bind_result = bind_payload.get("result") or {}
    upload_status = str(upload_result.get("status") or "not_requested")
    newly_bound = int(bind_result.get("newly_bound_total") or 0)
    already_bound = int(bind_result.get("already_bound_total") or 0)
    if upload_status == "not_requested":
        action = "bound_existing_upload"
    elif upload_status == "reused" and newly_bound:
        action = "reused_upload_and_bound"
    elif upload_status == "reused":
        action = "reused_upload_and_binding_already_exists"
    elif newly_bound:
        action = "uploaded_and_bound"
    elif already_bound:
        action = "uploaded_and_binding_already_exists"
    else:
        action = "completed"
    return print_json(
        {
            "ok": True,
            "action": action,
            "upload": upload_result,
            "binding": bind_result,
            "state_file": args.state_file,
        }
    )


def common_parent() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--web-base-url", default=None, help="OntologyStudio web base URL. Defaults to production.")
    parser.add_argument("--api-base-url", default=None, help="OntologyStudio API base URL. Defaults to web base URL.")
    return parser


def build_parser() -> argparse.ArgumentParser:
    common = common_parent()
    formatter = HelpFormatter
    parser = argparse.ArgumentParser(
        prog="ontology-builder",
        description="OntologyStudio local builder Python CLI. Run subcommands with --help for exact usage.",
        parents=[common],
        formatter_class=formatter,
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    auth = subparsers.add_parser("auth", help="OntologyStudio client code helpers.", formatter_class=formatter)
    auth_subparsers = auth.add_subparsers(dest="auth_command", required=True)
    auth_subparsers.add_parser("status", help="Check client code and Studio connectivity.").set_defaults(func=cmd_auth_status)
    auth_subparsers.add_parser("code-url", help="Open and print the OntologyStudio client code page URL.").set_defaults(func=cmd_auth_code_url)

    prompt = subparsers.add_parser("prompt", help="Read OntologyStudio builder prompts.", formatter_class=formatter)
    prompt_subparsers = prompt.add_subparsers(dest="prompt_command", required=True)
    prompt_get = prompt_subparsers.add_parser("get", help="Fetch a builder prompt by name.")
    prompt_get.add_argument("name")
    prompt_get.add_argument("--json", action="store_true")
    prompt_get.set_defaults(func=cmd_prompt_get)

    resource = subparsers.add_parser("resource", help="Read OntologyStudio builder resources.", formatter_class=formatter)
    resource_subparsers = resource.add_subparsers(dest="resource_command", required=True)
    resource_get = resource_subparsers.add_parser("get", help="Fetch a builder resource by key or URI.")
    resource_get.add_argument("key")
    resource_get.add_argument("--json", action="store_true")
    resource_get.set_defaults(func=cmd_resource_get)

    top = subparsers.add_parser("top", help="Top ontology local commands.", formatter_class=formatter)
    top_subparsers = top.add_subparsers(dest="top_command", required=True)
    top_validate = top_subparsers.add_parser(
        "validate",
        help="Validate top ontology JSON against the OntologyStudio/codex-api save contract.",
        description=(
            "Validate top ontology JSON before review or import. The contract matches "
            "OntologyStudio/codex-api content_json save rules: root keys must be classmate "
            "and relationships, class ids are required, and relationship endpoints must "
            "reference class ids."
        ),
        formatter_class=formatter,
    )
    top_validate.add_argument("--top", required=True, help="Path to top ontology JSON.")
    top_validate.add_argument("--report-json", help="Optional path to write validation report JSON.")
    top_validate.set_defaults(func=cmd_top_validate)
    top_compile = top_subparsers.add_parser("compile-constraints")
    top_compile.add_argument("--top", required=True)
    top_compile.add_argument("--out", required=True)
    top_compile.set_defaults(func=cmd_top_compile)
    top_render = top_subparsers.add_parser("render-review")
    top_render.add_argument("--top", required=True)
    top_render.add_argument("--out", required=True)
    top_render.set_defaults(func=cmd_top_render_review)

    business = subparsers.add_parser("business", help="Business ontology local commands.", formatter_class=formatter)
    business_subparsers = business.add_subparsers(dest="business_command", required=True)
    business_validate = business_subparsers.add_parser("validate-file")
    business_validate.add_argument("--top", required=True)
    business_validate.add_argument("--business", required=True)
    business_validate.add_argument("--report-json")
    business_validate.add_argument("--report-md")
    business_validate.add_argument("--process-name")
    business_validate.set_defaults(func=cmd_business_validate_file)

    neo4j = subparsers.add_parser("neo4j", help="Neo4j local commands.", formatter_class=formatter)
    neo4j_subparsers = neo4j.add_subparsers(dest="neo4j_command", required=True)
    neo4j_start = neo4j_subparsers.add_parser(
        "start",
        help="Start a local Neo4j Docker container for the current ontology workdir.",
        description=(
            "Start or reuse a local Neo4j Docker container. The command never pulls images; "
            "if the configured image is missing, it prints the docker pull command for the AI/user to run. "
            "By default Docker publishes Neo4j HTTP and Bolt ports automatically to avoid port conflicts."
        ),
        epilog=(
            "Examples:\n"
            "  python ../../bin/ontology-builder.py neo4j start\n"
            "  python ../../bin/ontology-builder.py neo4j start --name ontology-neo4j-demo --password ontology123"
        ),
        formatter_class=formatter,
    )
    neo4j_start.add_argument("--name", help="Docker container name. Defaults to ontology-builder-neo4j-{current-directory}.")
    neo4j_start.add_argument("--image", default=DEFAULT_NEO4J_IMAGE, help="Neo4j Docker image.")
    neo4j_start.add_argument("--password", default=DEFAULT_NEO4J_PASSWORD, help="Password used only when creating a new container.")
    neo4j_start.add_argument("--state-file", default="ontology-work/state/state.md")
    neo4j_start.add_argument("--wait-seconds", type=int, default=90, help="Seconds to wait for Neo4j Browser to respond.")
    neo4j_start.add_argument("--no-state", action="store_true", help="Do not update ontology-work/state/state.md.")
    neo4j_start.set_defaults(func=cmd_neo4j_start)
    neo4j_status = neo4j_subparsers.add_parser("status", help="Show local Neo4j container status and mapped URLs.")
    neo4j_status.add_argument("--name", help="Docker container name. Defaults to ontology-builder-neo4j-{current-directory}.")
    neo4j_status.add_argument("--image", default=DEFAULT_NEO4J_IMAGE)
    neo4j_status.add_argument("--state-file", default="ontology-work/state/state.md")
    neo4j_status.set_defaults(func=cmd_neo4j_status)
    neo4j_stop = neo4j_subparsers.add_parser("stop", help="Stop the local Neo4j Docker container for this workdir.")
    neo4j_stop.add_argument("--name", help="Docker container name. Defaults to ontology-builder-neo4j-{current-directory}.")
    neo4j_stop.add_argument("--image", default=DEFAULT_NEO4J_IMAGE)
    neo4j_stop.add_argument("--state-file", default="ontology-work/state/state.md")
    neo4j_stop.add_argument("--timeout", type=int, default=30)
    neo4j_stop.add_argument("--no-state", action="store_true", help="Do not update ontology-work/state/state.md.")
    neo4j_stop.set_defaults(func=cmd_neo4j_stop)
    neo4j_validate = neo4j_subparsers.add_parser("validate", help="Validate a local Neo4j business graph against a top ontology.")
    neo4j_validate.add_argument("--top", required=True)
    neo4j_validate.add_argument("--uri", required=True)
    neo4j_validate.add_argument("--user", required=True)
    neo4j_validate.add_argument("--password", required=True)
    neo4j_validate.add_argument("--database", default="neo4j")
    neo4j_validate.add_argument("--report-json")
    neo4j_validate.add_argument("--report-md")
    neo4j_validate.add_argument("--process-name")
    neo4j_validate.add_argument("--sample-limit", type=int)
    neo4j_validate.set_defaults(func=cmd_neo4j_validate)
    neo4j_query = neo4j_subparsers.add_parser("preview-query", help="Generate a read-only Cypher preview query.")
    neo4j_query.add_argument("--top", required=True)
    neo4j_query.add_argument("--business")
    neo4j_query.add_argument("--intent", default="查看当前插入数据")
    neo4j_query.add_argument("--limit", type=int, default=100)
    neo4j_query.set_defaults(func=cmd_neo4j_preview_query)
    neo4j_browser = neo4j_subparsers.add_parser(
        "preview-browser",
        help="Open Neo4j Browser and run a read-only Cypher query.",
        description=(
            "Open Neo4j Browser with Playwright and execute a read-only Cypher query. "
            "When --browser-url or --cypher is omitted, the command reads browser_url "
            "and recommended_query from ontology-work/state/state.md."
        ),
        epilog=(
            "Examples:\n"
            "  python ../../bin/ontology-builder.py neo4j preview-browser\n"
            "  python ../../bin/ontology-builder.py neo4j preview-browser --browser-url http://localhost:7475 --cypher \"MATCH (n) RETURN n LIMIT 100\""
        ),
        formatter_class=formatter,
    )
    neo4j_browser.add_argument("--browser-url")
    neo4j_browser.add_argument("--cypher")
    neo4j_browser.add_argument("--state-file", default="ontology-work/state/state.md")
    neo4j_browser.add_argument("--bolt-uri")
    neo4j_browser.add_argument("--username")
    neo4j_browser.add_argument("--password")
    neo4j_browser.add_argument("--headless", action="store_true")
    neo4j_browser.set_defaults(func=cmd_neo4j_preview_browser)
    neo4j_export = neo4j_subparsers.add_parser("export-import-json", help="Export Neo4j data plus top ontology JSON to an OntologyStudio import package.")
    neo4j_export.add_argument("--top-json", required=True)
    neo4j_export.add_argument("--uri", required=True)
    neo4j_export.add_argument("--user", required=True)
    neo4j_export.add_argument("--password", required=True)
    neo4j_export.add_argument("--database", default="neo4j")
    neo4j_export.add_argument("--config")
    neo4j_export.add_argument("--output", required=True)
    neo4j_export.add_argument("--version-id", default="imported")
    neo4j_export.add_argument("--ontology-name", default="GeneratedOntology")
    neo4j_export.add_argument("--source-name", default="neo4j")
    neo4j_export.add_argument("--pretty", action="store_true", default=True)
    neo4j_export.add_argument("--strict", action="store_true")
    neo4j_export.set_defaults(func=cmd_neo4j_export)

    runtime = subparsers.add_parser("runtime", help="Local runtime checks.", formatter_class=formatter)
    runtime_subparsers = runtime.add_subparsers(dest="runtime_command", required=True)
    runtime_check = runtime_subparsers.add_parser(
        "check",
        help="Check local runtime dependencies without installing them.",
        description=(
            "Check local runtime dependencies only. This command never installs packages, "
            "pulls Docker images, or changes the machine."
        ),
        epilog=(
            "Valid --scope values: python, neo4j, browser, all.\n"
            "Examples:\n"
            "  python ../../bin/ontology-builder.py runtime check --scope neo4j\n"
            "  python ../../bin/ontology-builder.py runtime check --scope browser"
        ),
        formatter_class=formatter,
    )
    runtime_check.add_argument(
        "--scope",
        choices=("python", "neo4j", "browser", "all"),
        default="all",
        help="Dependency group: python only; neo4j checks Docker, Neo4j driver, and neo4j:2026.02.2 image; browser checks Playwright and Chromium.",
    )
    runtime_check.set_defaults(func=cmd_runtime_check)
    sync = subparsers.add_parser("sync", help="OntologyStudio online sync commands.", formatter_class=formatter)
    sync_subparsers = sync.add_subparsers(dest="sync_command", required=True)
    sync_plan = sync_subparsers.add_parser("plan-import")
    sync_plan.add_argument("--import-file", required=True)
    sync_plan.add_argument("--skip-hash", action="store_true")
    sync_plan.set_defaults(func=cmd_sync_plan_import)
    sync_import = sync_subparsers.add_parser("import")
    sync_import.add_argument("--import-file", required=True)
    sync_import.add_argument("--state-file", default="ontology-work/state/studio-sync.json")
    sync_import.add_argument("--wait", action="store_true", default=True)
    sync_import.add_argument("--timeout-seconds", type=int, default=1800)
    sync_import.add_argument("--poll-interval", type=float, default=2.0)
    sync_import.set_defaults(func=cmd_sync_import)

    upload = subparsers.add_parser("resource-upload", help="Resource Library upload commands.", formatter_class=formatter)
    upload_subparsers = upload.add_subparsers(dest="upload_command", required=True)
    upload_plan = upload_subparsers.add_parser("plan", help="Plan local resources before upload.")
    upload_plan.add_argument("--path", action="append", dest="paths", default=[])
    upload_plan.add_argument("--state-file", default="ontology-work/state/studio-sync.json")
    upload_plan.add_argument("--workdir", default=".")
    upload_plan.set_defaults(func=cmd_resource_upload_plan)
    upload_only = upload_subparsers.add_parser("upload", help="Upload local resources to Studio workspace without binding.")
    upload_only.add_argument("--path", action="append", dest="paths", default=[])
    upload_only.add_argument("--state-file", default="ontology-work/state/studio-sync.json")
    upload_only.add_argument("--workdir", default=".")
    upload_only.add_argument("--force-upload", action="store_true", help="Upload again even when local state has an exact reusable upload.")
    upload_only.set_defaults(func=cmd_resource_upload)
    bind = upload_subparsers.add_parser(
        "bind",
        help="Bind already uploaded resources to an ontology base.",
        description=(
            "Bind the latest selected uploaded resources to an ontology base. "
            "The command first fetches current online bindings and only binds missing workspace paths."
        ),
        formatter_class=formatter,
    )
    bind.add_argument("--ontology-base-id")
    bind.add_argument("--state-file", default="ontology-work/state/studio-sync.json")
    bind.set_defaults(func=cmd_resource_bind)
    upload_status = upload_subparsers.add_parser(
        "status",
        help="Fetch current online resource bindings and compare them with local upload state.",
        description=(
            "Fetch currently bound Resource Library entries for an ontology base. "
            "If local upload state exists, the command also reports which selected local resources "
            "are already bound and which are missing."
        ),
        epilog=(
            "Examples:\n"
            "  python ../../bin/ontology-builder.py resource-upload status\n"
            "  python ../../bin/ontology-builder.py resource-upload status --ontology-base-id 123456"
        ),
        formatter_class=formatter,
    )
    upload_status.add_argument("--ontology-base-id")
    upload_status.add_argument("--state-file", default="ontology-work/state/studio-sync.json")
    upload_status.set_defaults(func=cmd_resource_status)
    apply = upload_subparsers.add_parser(
        "apply",
        help="Upload local resources when --path is provided, then bind missing selected resources to an ontology base.",
        description=(
            "Idempotent all-in-one resource sync. When --path is provided, the command first tries to reuse "
            "the latest upload recorded in local state, uploads only newly added files, and rejects same-path "
            "content changes because Studio Resource Library paths are not overwritten. It then binds selected "
            "resources to the ontology base and skips workspace paths that are already bound."
        ),
        formatter_class=formatter,
    )
    apply.add_argument("--path", action="append", dest="paths", default=[])
    apply.add_argument("--ontology-base-id")
    apply.add_argument("--state-file", default="ontology-work/state/studio-sync.json")
    apply.add_argument("--workdir", default=".")
    apply.add_argument("--force-upload", action="store_true", help="Upload again even when local state has an exact reusable upload.")
    apply.set_defaults(func=cmd_resource_apply)
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        return int(args.func(args))
    except RuntimeError as exc:
        return print_json({"ok": False, "error": str(exc)})


if __name__ == "__main__":
    raise SystemExit(main())
