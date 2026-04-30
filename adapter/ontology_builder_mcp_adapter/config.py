from __future__ import annotations

import os

DEFAULT_STUDIO_BASE_URL = "https://ontology-studio.item.com"
ENV_WEB_BASE_URL = "ONTOLOGY_STUDIO_WEB_BASE_URL"
ENV_API_BASE_URL = "ONTOLOGY_STUDIO_API_BASE_URL"
BUILDER_API_PATH = "/api/v1/ontology-builder"


def _normalize_base_url(value: str | None) -> str:
    value = (value or "").strip()
    if not value:
        return DEFAULT_STUDIO_BASE_URL
    return value.rstrip("/")


def get_web_base_url() -> str:
    return _normalize_base_url(os.getenv(ENV_WEB_BASE_URL))


def get_api_base_url() -> str:
    api_url = os.getenv(ENV_API_BASE_URL)
    if api_url and api_url.strip():
        return _normalize_base_url(api_url)
    return get_web_base_url()


def get_client_code_url() -> str:
    return f"{get_web_base_url()}/client-code"


def get_builder_api_url() -> str:
    return f"{get_api_base_url()}{BUILDER_API_PATH}"
