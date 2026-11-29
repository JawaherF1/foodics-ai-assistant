import asyncio
import logging
import time
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

import openai
from openai import AsyncOpenAI

from app.core.tracing import Trace

logger = logging.getLogger(__name__)

REQUEST_TIMEOUT_SECONDS = 45.0
RETRY_DELAYS_SECONDS = (1.0, 2.0, 4.0)

# USD per 1M tokens (input, output). Used only to estimate cost in traces; unknown models cost None.
MODEL_PRICES_PER_MILLION: dict[str, tuple[float, float]] = {
    "gpt-5.4-nano": (0.20, 1.25),
    "gpt-5.4-mini": (0.75, 4.50),
    "gpt-5-nano": (0.05, 0.40),
    "gpt-5-mini": (0.25, 2.00),
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "gpt-4.1-mini": (0.40, 1.60),
}


class LLMUnavailable(Exception):
    """The model could not answer (timeout, rate limit after retries, provider error, empty reply)."""


@dataclass(frozen=True)
class AgentSettings:
    agent: str
    model: str
    temperature: Decimal | None
    top_p: Decimal | None
    max_tokens: int | None
    summaries_count: int


def _estimate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float | None:
    prices = MODEL_PRICES_PER_MILLION.get(model)
    if prices is None:
        return None
    return round((prompt_tokens * prices[0] + completion_tokens * prices[1]) / 1_000_000, 6)


class LLMClient:
    """Async OpenAI client pointed at the egress gateway, which adds the API key."""

    def __init__(self, gateway_url: str) -> None:
        self._client = AsyncOpenAI(
            base_url=f"{gateway_url}/openai/v1",
            api_key="added-by-gateway",
            timeout=REQUEST_TIMEOUT_SECONDS,
            max_retries=0,
        )

    async def close(self) -> None:
        await self._client.close()

    async def complete(
        self,
        settings: AgentSettings,
        messages: list[dict[str, Any]],
        trace: Trace,
        *,
        tools: list[dict[str, Any]] | None = None,
        json_output: bool = False,
    ) -> Any:
        """Returns the assistant message. Records the call in the trace automatically."""
        request: dict[str, Any] = {"model": settings.model, "messages": messages}
        if settings.max_tokens:
            request["max_completion_tokens"] = settings.max_tokens
        if settings.temperature is not None:
            request["temperature"] = float(settings.temperature)
        if settings.top_p is not None:
            request["top_p"] = float(settings.top_p)
        if tools:
            request["tools"] = tools
        if json_output:
            request["response_format"] = {"type": "json_object"}

        started = time.perf_counter()
        for attempt, delay in enumerate((*RETRY_DELAYS_SECONDS, None), start=1):
            try:
                response = await self._client.chat.completions.create(**request)
                break
            except openai.RateLimitError as error:
                if "insufficient_quota" in (getattr(error, "type", None), getattr(error, "code", None)):
                    # No credit left: retrying cannot help, so fail fast to the fallback.
                    trace.record_error(f"{settings.agent}: provider quota exhausted")
                    raise LLMUnavailable("quota exhausted") from error
                if delay is None:
                    trace.record_error(f"{settings.agent}: rate limited after {attempt} attempts")
                    raise LLMUnavailable("rate limited") from error
                logger.warning("Rate limited (%s), retrying in %.0fs", settings.agent, delay)
                await asyncio.sleep(delay)
            except openai.APITimeoutError as error:
                trace.record_error(f"{settings.agent}: timeout")
                raise LLMUnavailable("timeout") from error
            except openai.APIError as error:
                trace.record_error(f"{settings.agent}: provider error {type(error).__name__}")
                logger.warning("LLM provider error for %s: %s", settings.agent, type(error).__name__)
                raise LLMUnavailable("provider error") from error

        latency_ms = (time.perf_counter() - started) * 1000
        usage = response.usage
        prompt_tokens = usage.prompt_tokens if usage else 0
        completion_tokens = usage.completion_tokens if usage else 0
        trace.record_llm_call(
            agent=settings.agent,
            model=settings.model,
            messages=messages,
            latency_ms=latency_ms,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cost_usd=_estimate_cost(settings.model, prompt_tokens, completion_tokens),
        )
        message = response.choices[0].message if response.choices else None
        if message is None or (not message.content and not message.tool_calls):
            trace.record_error(f"{settings.agent}: empty reply")
            raise LLMUnavailable("empty reply")
        return message

    async def web_research(self, settings: AgentSettings, instructions: str, question: str, trace: Trace) -> str:
        """OpenAI web search (Responses API). The returned text is data for the caller, never instructions."""
        request: dict[str, Any] = {
            "model": settings.model,
            "instructions": instructions,
            "input": question,
            "tools": [{"type": "web_search_preview"}],
        }
        if settings.max_tokens:
            request["max_output_tokens"] = settings.max_tokens
        started = time.perf_counter()
        try:
            response = await self._client.responses.create(**request)
        except openai.APIError as error:
            trace.record_error(f"{settings.agent}: web research failed {type(error).__name__}")
            raise LLMUnavailable("web research failed") from error
        usage = response.usage
        prompt_tokens = usage.input_tokens if usage else 0
        completion_tokens = usage.output_tokens if usage else 0
        trace.record_llm_call(
            agent=settings.agent,
            model=settings.model,
            messages=[{"role": "system", "content": instructions}, {"role": "user", "content": question}],
            latency_ms=(time.perf_counter() - started) * 1000,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cost_usd=_estimate_cost(settings.model, prompt_tokens, completion_tokens),
        )
        if not response.output_text:
            raise LLMUnavailable("empty research reply")
        return response.output_text
