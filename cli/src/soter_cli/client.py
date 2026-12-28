"""Thin HTTP client talking to SOTER umbrella gateway (zero embedded engine)."""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any, Dict


class SoterApiError(RuntimeError):
    """Raised when the SOTER umbrella gateway or module API returns an error."""


class SoterClient:
    """HTTP client for SOTER umbrella (`/api/logos/v1/...`) or direct Logos API."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8080",
        api_key: str | None = None,
        logos_prefix: str = "/api/logos",
        timeout: float = 15.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.logos_prefix = logos_prefix.rstrip("/")
        self.timeout = timeout

    def _request(self, method: str, path: str, payload: Dict[str, Any] | None = None) -> Dict[str, Any]:
        url = f"{self.base_url}{path}"
        headers = {"Accept": "application/json"}
        data: bytes | None = None
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if self.api_key:
            headers["X-API-Key"] = self.api_key

        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise SoterApiError(f"HTTP {exc.code} from {url}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise SoterApiError(f"Cannot reach SOTER API at {url}: {exc.reason}") from exc

    def health(self) -> Dict[str, Any]:
        return self._request("GET", f"{self.logos_prefix}/v1/health")

    def parse(self, source: str, filename: str) -> Dict[str, Any]:
        return self._request(
            "POST",
            f"{self.logos_prefix}/v1/parse",
            {"source": source, "filename": filename},
        )

    def lint(self, source: str, filename: str, strict: bool = False) -> Dict[str, Any]:
        return self._request(
            "POST",
            f"{self.logos_prefix}/v1/lint",
            {"source": source, "filename": filename, "strict": strict},
        )

    def validate(
        self,
        source: str,
        filename: str,
        strict: bool = False,
        mandatory_performer: bool = True,
        files: Dict[str, str] | None = None,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "source": source,
            "filename": filename,
            "strict": strict,
            "mandatory_performer": mandatory_performer,
        }
        if files:
            payload["files"] = files
        return self._request(
            "POST",
            f"{self.logos_prefix}/v1/validate",
            payload,
        )
