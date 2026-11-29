"""Client for the egress gateway. The backend holds no third-party keys."""

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class GatewayError(Exception):
    pass


class GatewayClient:
    def __init__(self, gateway_url: str) -> None:
        self._http = httpx.AsyncClient(base_url=gateway_url, timeout=httpx.Timeout(300.0, connect=5.0))

    async def close(self) -> None:
        await self._http.aclose()

    async def send_email(self, *, sender: str, recipient: str, subject: str, html: str) -> None:
        response = await self._http.post(
            "/resend/emails",
            json={"from": sender, "to": [recipient], "subject": subject, "html": html},
        )
        if response.status_code >= 300:
            logger.warning("Email send failed with status %d", response.status_code)
            raise GatewayError(f"email send failed: {response.status_code}")

    async def run_apify_actor(self, actor_id: str, actor_input: dict[str, Any]) -> list[dict[str, Any]]:
        response = await self._http.post(f"/apify/v2/acts/{actor_id}/run-sync-get-dataset-items", json=actor_input)
        if response.status_code >= 300:
            logger.warning("Apify actor %s failed with status %d", actor_id, response.status_code)
            raise GatewayError(f"apify actor failed: {response.status_code}")
        return response.json()

    async def ensure_public_bucket(self, bucket: str) -> None:
        response = await self._http.post("/supabase/storage/v1/bucket", json={"id": bucket, "name": bucket, "public": True})
        already_exists = response.status_code in (400, 409) and "already exists" in response.text.lower()
        if response.status_code >= 300 and not already_exists:
            raise GatewayError(f"bucket create failed: {response.status_code} {response.text[:200]}")

    async def upload_object(self, bucket: str, object_path: str, content: bytes, content_type: str) -> None:
        response = await self._http.post(
            f"/supabase/storage/v1/object/{bucket}/{object_path}",
            content=content,
            headers={"Content-Type": content_type, "x-upsert": "true", "cache-control": "max-age=31536000"},
        )
        if response.status_code >= 300:
            raise GatewayError(f"upload failed: {response.status_code} {response.text[:200]}")
