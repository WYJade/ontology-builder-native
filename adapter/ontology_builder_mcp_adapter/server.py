from __future__ import annotations

from fastmcp import FastMCP

from .config import get_api_base_url, get_builder_api_url, get_client_code_url, get_web_base_url
from .local_tools import add_optional, cancel_local_job, get_local_job, list_local_jobs, run_script, start_script_job
from .state import state
from .studio_client import (
    StudioMCPError,
    call_studio_tool,
    get_studio_prompt_text,
    read_studio_resource_text,
)

ALLOWED_PROMPTS = {
    "builder_bootstrap",
    "builder_local_tool_mapping",
    "builder_workdir_spec",
    "builder_import_package_spec",
    "builder_top_ontology_template_notes",
}

ALLOWED_RESOURCES = {
    "ontology-builder://templates/top-ontology/ai-dev-top-ontology-template.json",
    "ontology-builder://templates/business-ontology/business-ontology-json-template.json",
    "ontology-builder://examples/neo4j-export-config-example.json",
}

adapter_mcp = FastMCP(
    name="Ontology Builder Local Adapter",
    version="0.1.0",
    instructions=(
        "Local stdio MCP adapter for Ontology Builder. "
        "Call builder_set_client_code after the user copies a Studio client code, "
        "then call builder_get_session to verify connectivity."
    ),
)


@adapter_mcp.tool(
    name="builder_get_adapter_status",
    description="Return local adapter status without exposing the client code.",
)
def builder_get_adapter_status() -> dict:
    return {
        "ok": True,
        "service": "ontology-builder-local-adapter",
        "web_base_url": get_web_base_url(),
        "api_base_url": get_api_base_url(),
        "client_code_url": get_client_code_url(),
        "builder_api_url": get_builder_api_url(),
        "client_code_set": state.has_client_code,
    }


@adapter_mcp.tool(
    name="builder_set_client_code",
    description="Store a short-lived Studio client code in adapter memory. The code is never written to disk.",
)
def builder_set_client_code(code: str) -> dict:
    state.set_client_code(code)
    return {
        "ok": True,
        "client_code_set": True,
        "message": "Client code is stored in adapter memory only. It will be lost when the adapter process exits.",
    }


@adapter_mcp.tool(
    name="builder_clear_client_code",
    description="Clear the in-memory Studio client code from the local adapter.",
)
def builder_clear_client_code() -> dict:
    state.clear_client_code()
    return {"ok": True, "client_code_set": False}


@adapter_mcp.tool(
    name="builder_load_prompt",
    description="Load an allowed Ontology Builder prompt through the local adapter for clients that do not expose MCP prompts directly.",
)
async def builder_load_prompt(name: str) -> dict:
    prompt_name = (name or "").strip()
    if prompt_name not in ALLOWED_PROMPTS:
        return {
            "ok": False,
            "error": f"Unsupported prompt: {prompt_name}",
            "allowed_prompts": sorted(ALLOWED_PROMPTS),
        }
    try:
        content = await get_studio_prompt_text(state.client_code or "", prompt_name)
    except StudioMCPError as exc:
        return {
            "ok": False,
            "error": str(exc),
            "client_code_set": state.has_client_code,
            "builder_api_url": get_builder_api_url(),
        }
    return {"ok": True, "name": prompt_name, "content": content}


@adapter_mcp.tool(
    name="builder_read_resource",
    description="Read an allowed Ontology Builder resource through the local adapter for clients that do not expose MCP resources directly.",
)
async def builder_read_resource(uri: str) -> dict:
    resource_uri = (uri or "").strip()
    if resource_uri not in ALLOWED_RESOURCES:
        return {
            "ok": False,
            "error": f"Unsupported resource: {resource_uri}",
            "allowed_resources": sorted(ALLOWED_RESOURCES),
        }
    try:
        content = await read_studio_resource_text(state.client_code or "", resource_uri)
    except StudioMCPError as exc:
        return {
            "ok": False,
            "error": str(exc),
            "client_code_set": state.has_client_code,
            "builder_api_url": get_builder_api_url(),
        }
    return {"ok": True, "uri": resource_uri, "content": content}


async def _proxy_prompt(prompt_name: str) -> str:
    try:
        return await get_studio_prompt_text(state.client_code or "", prompt_name)
    except StudioMCPError as exc:
        return (
            f"Unable to load Studio Builder API prompt `{prompt_name}` through the local adapter.\n\n"
            f"Reason: {exc}\n\n"
            "Call `builder_set_client_code` with a valid Studio client code first."
        )


async def _proxy_resource(resource_uri: str) -> str:
    return await read_studio_resource_text(state.client_code or "", resource_uri)


@adapter_mcp.prompt(
    name="builder_bootstrap",
    description="Proxy prompt for core Ontology Builder instructions.",
)
async def builder_bootstrap() -> str:
    return await _proxy_prompt("builder_bootstrap")


@adapter_mcp.prompt(
    name="builder_local_tool_mapping",
    description="Proxy prompt for selecting local adapter MCP tools.",
)
async def builder_local_tool_mapping() -> str:
    return await _proxy_prompt("builder_local_tool_mapping")


@adapter_mcp.prompt(
    name="builder_workdir_spec",
    description="Proxy prompt for workdir specification instructions.",
)
async def builder_workdir_spec() -> str:
    return await _proxy_prompt("builder_workdir_spec")


@adapter_mcp.prompt(
    name="builder_import_package_spec",
    description="Proxy prompt for import package specification instructions.",
)
async def builder_import_package_spec() -> str:
    return await _proxy_prompt("builder_import_package_spec")


@adapter_mcp.prompt(
    name="builder_top_ontology_template_notes",
    description="Proxy prompt for top ontology template notes.",
)
async def builder_top_ontology_template_notes() -> str:
    return await _proxy_prompt("builder_top_ontology_template_notes")


@adapter_mcp.resource(
    "ontology-builder://templates/top-ontology/ai-dev-top-ontology-template.json",
    name="top_ontology_template_ai_dev",
    description="Proxy resource for the AI development top ontology template JSON.",
    mime_type="application/json",
)
async def top_ontology_template_ai_dev() -> str:
    return await _proxy_resource("ontology-builder://templates/top-ontology/ai-dev-top-ontology-template.json")


@adapter_mcp.resource(
    "ontology-builder://templates/business-ontology/business-ontology-json-template.json",
    name="business_ontology_json_template",
    description="Proxy resource for the business ontology JSON template.",
    mime_type="application/json",
)
async def business_ontology_json_template() -> str:
    return await _proxy_resource("ontology-builder://templates/business-ontology/business-ontology-json-template.json")


@adapter_mcp.resource(
    "ontology-builder://examples/neo4j-export-config-example.json",
    name="neo4j_export_config_example",
    description="Proxy resource for the Neo4j export config example JSON.",
    mime_type="application/json",
)
async def neo4j_export_config_example() -> str:
    return await _proxy_resource("ontology-builder://examples/neo4j-export-config-example.json")


@adapter_mcp.tool(
    name="builder_get_session",
    description="Verify Studio Builder API connectivity and return the authenticated Studio session context.",
)
async def builder_get_session() -> dict:
    try:
        data = await call_studio_tool(state.client_code or "", "builder_get_session", {})
    except StudioMCPError as exc:
        return {
            "ok": False,
            "service": "ontology-builder-local-adapter",
            "error": str(exc),
            "client_code_set": state.has_client_code,
            "builder_api_url": get_builder_api_url(),
        }

    if isinstance(data, dict):
        data.setdefault("via", "ontology-builder-local-adapter")
        return data
    return {"ok": True, "service": "ontology-builder-local-adapter", "result": data}


@adapter_mcp.tool(
    name="builder_get_local_job",
    description="Get the status/result of a background local adapter job.",
)
def builder_get_local_job(job_id: str) -> dict:
    return get_local_job(job_id)


@adapter_mcp.tool(
    name="builder_list_local_jobs",
    description="List background local adapter jobs in the current adapter process.",
)
def builder_list_local_jobs() -> dict:
    return list_local_jobs()


@adapter_mcp.tool(
    name="builder_cancel_local_job",
    description="Cancel a running background local adapter job.",
)
def builder_cancel_local_job(job_id: str) -> dict:
    return cancel_local_job(job_id)


@adapter_mcp.tool(
    name="builder_compile_top_constraints",
    description="Run the local top ontology constraint compiler against local files.",
)
def builder_compile_top_constraints(top: str, out: str) -> dict:
    return run_script("compile_top_constraints.py", ["--top", top, "--out", out])


@adapter_mcp.tool(
    name="builder_render_top_ontology_review",
    description="Render a local top ontology JSON file into a local self-contained HTML review page.",
)
def builder_render_top_ontology_review(top: str, out: str) -> dict:
    return run_script("render_top_ontology_review.py", ["--top", top, "--out", out])


@adapter_mcp.tool(
    name="builder_validate_business_ontology_file",
    description="Validate a local business ontology JSON file against a local top ontology JSON file.",
)
def builder_validate_business_ontology_file(
    top: str,
    business: str,
    report_json: str | None = None,
    report_md: str | None = None,
    process_name: str | None = None,
) -> dict:
    args = ["--top", top, "--business", business]
    add_optional(args, "--report-json", report_json)
    add_optional(args, "--report-md", report_md)
    add_optional(args, "--process-name", process_name)
    return run_script("validate_business_ontology.py", args)


@adapter_mcp.tool(
    name="builder_validate_neo4j_business_ontology",
    description="Validate local Neo4j business ontology data against a local top ontology JSON file.",
)
def builder_validate_neo4j_business_ontology(
    top: str,
    uri: str,
    user: str,
    password: str,
    database: str = "neo4j",
    report_json: str | None = None,
    report_md: str | None = None,
    process_name: str | None = None,
    sample_limit: int | None = None,
) -> dict:
    args = ["--top", top, "--uri", uri, "--user", user, "--password", password, "--database", database]
    add_optional(args, "--report-json", report_json)
    add_optional(args, "--report-md", report_md)
    add_optional(args, "--process-name", process_name)
    add_optional(args, "--sample-limit", sample_limit)
    return start_script_job("validate_neo4j_business_ontology.py", args, timeout_seconds=None)


@adapter_mcp.tool(
    name="builder_generate_neo4j_preview_query",
    description="Generate a read-only Cypher preview query from local ontology files and a preview intent.",
)
def builder_generate_neo4j_preview_query(
    top: str,
    business: str | None = None,
    intent: str = "查看当前插入数据",
    limit: int = 100,
) -> dict:
    args = ["--top", top, "--intent", intent, "--limit", str(limit)]
    add_optional(args, "--business", business)
    return run_script("generate_neo4j_preview_query.py", args)


@adapter_mcp.tool(
    name="builder_preview_neo4j_browser",
    description="Open local Neo4j Browser with Playwright and execute a read-only Cypher query. Requires explicit user confirmation.",
)
def builder_preview_neo4j_browser(
    browser_url: str,
    cypher: str,
    bolt_uri: str | None = None,
    username: str | None = None,
    password: str | None = None,
    headless: bool = False,
    confirmed: bool = False,
) -> dict:
    if not confirmed:
        return {
            "ok": False,
            "error": "This tool opens a local browser. Ask the user for explicit confirmation, then call again with confirmed=true.",
        }
    args = ["--browser-url", browser_url, "--cypher", cypher]
    add_optional(args, "--bolt-uri", bolt_uri)
    add_optional(args, "--username", username)
    add_optional(args, "--password", password)
    if headless:
        args.append("--headless")
    return start_script_job("preview_neo4j_browser.py", args, timeout_seconds=None)


@adapter_mcp.tool(
    name="builder_ensure_playwright_runtime",
    description="Install/check local Playwright runtime. Requires explicit user confirmation because it may install packages/browser runtime.",
)
def builder_ensure_playwright_runtime(skip_browser_install: bool = False, confirmed: bool = False) -> dict:
    if not confirmed:
        return {
            "ok": False,
            "error": "This tool may install local Python/browser dependencies. Ask the user for explicit confirmation, then call again with confirmed=true.",
        }
    args: list[str] = []
    if skip_browser_install:
        args.append("--skip-browser-install")
    return start_script_job("ensure_playwright_runtime.py", args, timeout_seconds=None, initial_wait_seconds=3.0)


@adapter_mcp.tool(
    name="builder_export_neo4j_to_studio_import",
    description="Export local Neo4j graph data into a local OntologyStudio import package JSON file.",
)
def builder_export_neo4j_to_studio_import(
    top_json: str,
    uri: str,
    user: str,
    password: str,
    output: str,
    database: str = "neo4j",
    config: str | None = None,
    version_id: str = "imported",
    ontology_name: str = "GeneratedOntology",
    source_name: str = "neo4j",
    pretty: bool = True,
    strict: bool = False,
) -> dict:
    args = [
        "--top-json",
        top_json,
        "--uri",
        uri,
        "--user",
        user,
        "--password",
        password,
        "--database",
        database,
        "--output",
        output,
        "--version-id",
        version_id,
        "--ontology-name",
        ontology_name,
        "--source-name",
        source_name,
    ]
    add_optional(args, "--config", config)
    if pretty:
        args.append("--pretty")
    if strict:
        args.append("--strict")
    return start_script_job("neo4j_to_studio_import.py", args, timeout_seconds=None)


@adapter_mcp.tool(
    name="builder_plan_studio_sync",
    description="Plan the local OntologyStudio import JSON before uploading it to Studio. Does not upload file content.",
)
def builder_plan_studio_sync(
    import_file: str,
    skip_hash: bool = False,
) -> dict:
    args = ["--import-file", import_file]
    if skip_hash:
        args.append("--skip-hash")
    return start_script_job("plan_studio_sync.py", args, timeout_seconds=None)


@adapter_mcp.tool(
    name="builder_import_ontology_to_studio",
    description="Upload a local OntologyStudio import JSON to Studio, wait for import, and save the online ontology IDs locally.",
)
def builder_import_ontology_to_studio(
    import_file: str,
    state_file: str = "ontology-work/state/studio-sync.json",
    wait: bool = True,
    timeout_seconds: int = 1800,
    confirmed: bool = False,
) -> dict:
    if not confirmed:
        return {
            "ok": False,
            "error": "This tool uploads a local ontology import JSON and creates an online ontology base. Ask the user for explicit confirmation, then call again with confirmed=true.",
        }
    if not state.has_client_code:
        return {"ok": False, "error": "Missing client code. Call builder_set_client_code first."}
    args = [
        "--api-base-url",
        get_api_base_url(),
        "--client-code",
        state.client_code or "",
        "--import-file",
        import_file,
        "--state-file",
        state_file,
        "--timeout-seconds",
        str(timeout_seconds),
    ]
    if wait:
        args.append("--wait")
    return start_script_job("import_ontology_to_studio.py", args, timeout_seconds=timeout_seconds + 60)


@adapter_mcp.tool(
    name="builder_plan_resource_upload",
    description="Plan local resource files before uploading them to Studio Resource Library. Does not upload file content.",
)
def builder_plan_resource_upload(
    paths: list[str],
    ontology_base_id: str | None = None,
    state_file: str = "ontology-work/state/studio-sync.json",
    workdir: str = ".",
) -> dict:
    args = ["--state-file", state_file, "--workdir", workdir]
    add_optional(args, "--ontology-base-id", ontology_base_id)
    for path in paths or []:
        args.extend(["--path", path])
    return start_script_job("plan_resource_upload.py", args, timeout_seconds=None)


@adapter_mcp.tool(
    name="builder_upload_bind_resources_to_studio",
    description="Upload local resource files to Studio Resource Library and bind them to the online ontology base.",
)
def builder_upload_bind_resources_to_studio(
    paths: list[str],
    ontology_base_id: str | None = None,
    state_file: str = "ontology-work/state/studio-sync.json",
    workdir: str = ".",
    confirmed: bool = False,
    timeout_seconds: int = 1800,
) -> dict:
    if not confirmed:
        return {
            "ok": False,
            "error": "This tool uploads local files to Studio Resource Library and binds them to an ontology base. Ask the user for explicit confirmation, then call again with confirmed=true.",
        }
    if not state.has_client_code:
        return {"ok": False, "error": "Missing client code. Call builder_set_client_code first."}
    args = [
        "--api-base-url",
        get_api_base_url(),
        "--client-code",
        state.client_code or "",
        "--state-file",
        state_file,
        "--workdir",
        workdir,
    ]
    add_optional(args, "--ontology-base-id", ontology_base_id)
    for path in paths or []:
        args.extend(["--path", path])
    return start_script_job("upload_bind_resources_to_studio.py", args, timeout_seconds=timeout_seconds + 60)


def main() -> None:
    adapter_mcp.run(transport="stdio", show_banner=False)


if __name__ == "__main__":
    main()
