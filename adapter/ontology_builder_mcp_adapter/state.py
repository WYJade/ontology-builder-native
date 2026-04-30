from __future__ import annotations

from dataclasses import dataclass


@dataclass
class AdapterState:
    client_code: str | None = None

    def set_client_code(self, code: str) -> None:
        cleaned = (code or "").strip()
        if cleaned.lower().startswith("bearer "):
            cleaned = cleaned[7:].strip()
        if not cleaned:
            raise ValueError("client code is empty")
        self.client_code = cleaned

    def clear_client_code(self) -> None:
        self.client_code = None

    @property
    def has_client_code(self) -> bool:
        return bool(self.client_code)


state = AdapterState()
