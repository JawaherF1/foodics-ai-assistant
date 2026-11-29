"""Copy dish images and restaurant logos from indexmenus.com to Supabase Storage (public bucket
"images"), then point image_url / logo_url at the copies. Safe to re-run: only URLs that still
point at indexmenus.com are processed.

Usage: python -m app.jobs.upload_images
"""

import asyncio
import logging
import mimetypes
import os
import re
from urllib.parse import unquote, urlparse

import httpx

from app.core.gateway import GatewayError
from app.jobs.runtime import configure_logging, job_runtime
from app.repositories.dish_repo import DishRepo

logger = logging.getLogger(__name__)

SOURCE_PREFIX = "https://indexmenus.com/"
BUCKET = "images"
OBJECT_FOLDER = "indexmenus"
SECONDS_BETWEEN_DOWNLOADS = 1.5
ALLOWED_CONTENT_TYPES = ("image/jpeg", "image/png", "image/webp", "image/gif")


def _object_name(url: str) -> str:
    filename = unquote(urlparse(url).path.rsplit("/", 1)[-1])
    return re.sub(r"[^\w.-]", "_", filename) or "image"


async def _main() -> None:
    supabase_url = os.environ["SUPABASE_URL"].rstrip("/")
    async with job_runtime() as runtime, httpx.AsyncClient(
        timeout=30, follow_redirects=True, headers={"User-Agent": "Mozilla/5.0 (demo image copy)"}
    ) as downloader:
        await runtime.gateway.ensure_public_bucket(BUCKET)
        dishes = DishRepo(runtime.database)
        urls = await dishes.list_external_image_urls(SOURCE_PREFIX)
        logger.info("%d images to copy", len(urls))
        copied, failed = 0, []
        for index, url in enumerate(urls, start=1):
            try:
                response = await downloader.get(url)
                content_type = response.headers.get("content-type", "").split(";")[0] or mimetypes.guess_type(url)[0] or ""
                if response.status_code != 200 or content_type not in ALLOWED_CONTENT_TYPES:
                    raise ValueError(f"HTTP {response.status_code}, {content_type or 'no content type'}")
                object_path = f"{OBJECT_FOLDER}/{_object_name(url)}"
                await runtime.gateway.upload_object(BUCKET, object_path, response.content, content_type)
                public_url = f"{supabase_url}/storage/v1/object/public/{BUCKET}/{object_path}"
                await dishes.replace_image_url(url, public_url)
                copied += 1
            except (httpx.HTTPError, ValueError, GatewayError) as error:
                failed.append(url)
                logger.warning("Image %d/%d failed (%s): %s", index, len(urls), error, url)
            await asyncio.sleep(SECONDS_BETWEEN_DOWNLOADS)
        logger.info("Copied %d images; %d failed (they keep their original link)", copied, len(failed))


if __name__ == "__main__":
    configure_logging()
    asyncio.run(_main())
