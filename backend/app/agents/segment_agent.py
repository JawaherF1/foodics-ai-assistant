"""Nightly segment learning: one plain-text report per country|gender|age band."""

import json
import logging
from collections import defaultdict
from pathlib import Path

from app.core.agent_settings import load_agent_settings
from app.core.database import Database, Row
from app.core.llm import LLMClient, LLMUnavailable
from app.core.tracing import Trace
from app.repositories.segment_repo import SegmentRepo
from app.services.segments import age_band, segment_key

logger = logging.getLogger(__name__)

PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "segment_report.md"
MAX_CUSTOMERS_PER_SEGMENT = 40


def _anonymous_material(rows: list[Row]) -> list[dict]:
    return [
        {"customer_report": row["ai_profile"], "ordered": row["ordered"], "conversation_summaries": row["conversation_summaries"]}
        for row in rows[:MAX_CUSTOMERS_PER_SEGMENT]
    ]


async def run_segment_learning(database: Database, llm: LLMClient) -> dict[str, int]:
    segments = SegmentRepo(database)
    customers_by_segment: dict[str, list[Row]] = defaultdict(list)
    for row in await segments.list_segment_material():
        key = segment_key(row["country_code"], row["gender"], row["birth_date"])
        if key:
            customers_by_segment[key].append(row)

    settings = await load_agent_settings(database, "segment")
    written: dict[str, int] = {}
    for key, rows in sorted(customers_by_segment.items()):
        trace = Trace()
        messages = [
            {"role": "system", "content": PROMPT_PATH.read_text(encoding="utf-8")},
            {"role": "user", "content": json.dumps(
                {"segment": key, "customers": _anonymous_material(rows)}, ensure_ascii=False, default=str
            )},
        ]
        try:
            message = await llm.complete(settings, messages, trace, json_output=True)
            report = str(json.loads(message.content or "{}").get("report", "")).strip()
        except (LLMUnavailable, json.JSONDecodeError):
            logger.warning("Segment report failed for %s", key)
            continue
        if report:
            first = rows[0]
            await segments.upsert(
                segment_key=key,
                country_id=first["country_id"],
                gender=first["gender"],
                age_band=age_band(first["birth_date"]),
                report=report,
            )
            written[key] = len(rows)
    return written
