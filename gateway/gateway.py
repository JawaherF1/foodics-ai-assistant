"""Egress gateway: the only service that holds third-party API keys.

The backend calls /openai/..., /apify/... and /resend/... on the internal network.
Only allow-listed method + path pairs are forwarded; the gateway adds the key.
"""

import logging
import os
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path

import httpx
from fastapi import FastAPI, Request, Response

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("gateway")

SECRETS_DIR = Path("/run/secrets")
UPSTREAM_TIMEOUT = httpx.Timeout(120.0, connect=10.0)
FORWARDED_REQUEST_HEADERS = ("content-type", "accept", "x-upsert", "cache-control")
FORWARDED_RESPONSE_HEADERS = ("content-type", "retry-after", "x-request-id")


@dataclass(frozen=True)
class Upstream:
    base_url: str
    secret_name: str
    allowed_routes: tuple[tuple[str, re.Pattern[str]], ...]
    # Supabase expects the key in an "apikey" header; legacy JWT keys also go in Authorization.
    uses_supabase_headers: bool = False


UPSTREAMS: dict[str, Upstream] = {
    "openai": Upstream(
        base_url="https://api.openai.com",
        secret_name="openai_api_key",
        allowed_routes=(
            ("POST", re.compile(r"v1/chat/completions")),
            ("POST", re.compile(r"v1/responses")),
        ),
    ),
    "apify": Upstream(
        base_url="https://api.apify.com",
        secret_name="apify_token",
        allowed_routes=(
            ("POST", re.compile(r"v2/acts/[\w~.-]+/run-sync-get-dataset-items")),
            ("GET", re.compile(r"v2/acts/[\w~.-]+")),
        ),
    ),
    "resend": Upstream(
        base_url="https://api.resend.com",
        secret_name="resend_api_key",
        allowed_routes=(("POST", re.compile(r"emails")),),
    ),
    "supabase": Upstream(
        base_url=os.environ.get("SUPABASE_URL", ""),
        secret_name="supabase_service_role_key",
        allowed_routes=(
            ("POST", re.compile(r"storage/v1/bucket")),
            ("POST", re.compile(r"storage/v1/object/images/(?!.*\.\.)[\w./-]+")),
        ),
        uses_supabase_headers=True,
    ),
}


def _read_secret(name: str) -> str:
    return (SECRETS_DIR / name).read_text(encoding="utf-8").strip()


def _is_configured(upstream: Upstream) -> bool:
    secret_file = SECRETS_DIR / upstream.secret_name
    return bool(upstream.base_url) and secret_file.is_file() and secret_file.stat().st_size > 0


def _is_allowed(upstream: Upstream, method: str, path: str) -> bool:
    return any(method == allowed_method and pattern.fullmatch(path) for allowed_method, pattern in upstream.allowed_routes)


http_client = httpx.AsyncClient(timeout=UPSTREAM_TIMEOUT)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    await http_client.aclose()


app = FastAPI(title="Foodics egress gateway", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.api_route("/{service}/{path:path}", methods=["GET", "POST"])
async def forward(service: str, path: str, request: Request) -> Response:
    upstream = UPSTREAMS.get(service)
    if upstream is not None and not _is_configured(upstream):
        return Response(status_code=503, content=b'{"error":"upstream not configured"}', media_type="application/json")
    if upstream is None or not _is_allowed(upstream, request.method, path):
        logger.warning("Blocked %s /%s/%s", request.method, service, path)
        return Response(status_code=403, content=b'{"error":"route not allowed"}', media_type="application/json")

    headers = {name: value for name, value in request.headers.items() if name.lower() in FORWARDED_REQUEST_HEADERS}
    secret = _read_secret(upstream.secret_name)
    if upstream.uses_supabase_headers:
        headers["apikey"] = secret
        if secret.startswith("eyJ"):
            headers["Authorization"] = f"Bearer {secret}"
    else:
        headers["Authorization"] = f"Bearer {secret}"
    try:
        upstream_response = await http_client.request(
            request.method,
            f"{upstream.base_url}/{path}",
            params=request.query_params,
            content=await request.body(),
            headers=headers,
        )
    except httpx.TimeoutException:
        logger.warning("Upstream timeout %s /%s/%s", request.method, service, path)
        return Response(status_code=504, content=b'{"error":"upstream timeout"}', media_type="application/json")
    except httpx.HTTPError:
        logger.exception("Upstream error %s /%s/%s", request.method, service, path)
        return Response(status_code=502, content=b'{"error":"upstream unavailable"}', media_type="application/json")

    logger.info("%s /%s/%s -> %d", request.method, service, path, upstream_response.status_code)
    response_headers = {
        name: value for name, value in upstream_response.headers.items() if name.lower() in FORWARDED_RESPONSE_HEADERS
    }
    return Response(
        status_code=upstream_response.status_code,
        content=upstream_response.content,
        headers=response_headers,
    )
