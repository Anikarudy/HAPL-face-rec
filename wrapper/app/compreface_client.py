from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Optional

import httpx


@dataclass(frozen=True)
class CompreFaceError(Exception):
    kind: str
    message: str
    status_code: Optional[int] = None


class CompreFaceClient:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        timeout_seconds: float = 30.0,
    ):
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._client = httpx.Client(
            timeout=httpx.Timeout(timeout_seconds, connect=10.0, read=timeout_seconds),
        )

    def _headers(self) -> dict[str, str]:
        if not self._api_key:
            raise CompreFaceError(kind="compreface_unavailable", message="COMPREFACE_API_KEY is not configured")
        return {"x-api-key": self._api_key}

    def enroll_face_multipart(self, *, subject: str, file_bytes: bytes, filename: str) -> dict[str, Any]:
        url = f"{self._base_url}/api/v1/recognition/faces"
        try:
            resp = self._client.post(
                url,
                params={"subject": subject},
                headers=self._headers(),
                files={"file": (filename, file_bytes)},
            )
        except httpx.RequestError as e:
            raise CompreFaceError(kind="compreface_unavailable", message=str(e))
        return self._handle_json_response(resp)

    def enroll_face_base64(self, *, subject: str, base64_value: str) -> dict[str, Any]:
        url = f"{self._base_url}/api/v1/recognition/faces"
        try:
            resp = self._client.post(
                url,
                params={"subject": subject},
                headers={**self._headers(), "Content-Type": "application/json"},
                content=json.dumps({"file": base64_value}),
            )
        except httpx.RequestError as e:
            raise CompreFaceError(kind="compreface_unavailable", message=str(e))
        return self._handle_json_response(resp)

    def verify_by_image_id_multipart(self, *, image_id: str, file_bytes: bytes, filename: str, limit: int = 2) -> dict[str, Any]:
        url = f"{self._base_url}/api/v1/recognition/faces/{image_id}/verify"
        try:
            resp = self._client.post(
                url,
                params={"limit": limit},
                headers=self._headers(),
                files={"file": (filename, file_bytes)},
            )
        except httpx.RequestError as e:
            raise CompreFaceError(kind="compreface_unavailable", message=str(e))
        return self._handle_json_response(resp)

    def verify_by_image_id_base64(self, *, image_id: str, base64_value: str, limit: int = 2) -> dict[str, Any]:
        url = f"{self._base_url}/api/v1/recognition/faces/{image_id}/verify"
        try:
            resp = self._client.post(
                url,
                params={"limit": limit},
                headers={**self._headers(), "Content-Type": "application/json"},
                content=json.dumps({"file": base64_value}),
            )
        except httpx.RequestError as e:
            raise CompreFaceError(kind="compreface_unavailable", message=str(e))
        return self._handle_json_response(resp)

    def ping(self) -> bool:
        # Lightweight check: CompreFace UI (nginx) should respond.
        url = f"{self._base_url}/"
        try:
            resp = self._client.get(url, timeout=5.0)
            return 200 <= resp.status_code < 500
        except httpx.RequestError:
            return False

    @staticmethod
    def _handle_json_response(resp: httpx.Response) -> dict[str, Any]:
        if resp.status_code >= 500:
            raise CompreFaceError(
                kind="compreface_unavailable",
                message=f"CompreFace server error ({resp.status_code})",
                status_code=resp.status_code,
            )
        try:
            payload = resp.json()
        except Exception:
            raise CompreFaceError(
                kind="compreface_bad_response",
                message=f"CompreFace returned non-JSON ({resp.status_code})",
                status_code=resp.status_code,
            )
        if resp.status_code >= 400:
            # Keep the message short but useful.
            msg = payload.get("message") if isinstance(payload, dict) else None
            raise CompreFaceError(
                kind="compreface_bad_response",
                message=msg or f"CompreFace error ({resp.status_code})",
                status_code=resp.status_code,
            )
        if not isinstance(payload, dict):
            raise CompreFaceError(
                kind="compreface_bad_response",
                message="CompreFace returned unexpected JSON shape",
                status_code=resp.status_code,
            )
        return payload
