"""Automatic trace of every AI call, stored in messages.metadata. Agents never write traces themselves."""

import time
from dataclasses import dataclass, field
from typing import Any

MAX_TRACED_TEXT = 4000


def _clip(value: Any) -> Any:
    if isinstance(value, str) and len(value) > MAX_TRACED_TEXT:
        return value[:MAX_TRACED_TEXT] + "…"
    return value


@dataclass
class Trace:
    prompt_version: str | None = None
    llm_calls: list[dict[str, Any]] = field(default_factory=list)
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    safety: dict[str, Any] = field(default_factory=lambda: {"flagged": False, "rejections": [], "review_notes": []})
    errors: list[str] = field(default_factory=list)
    started_at: float = field(default_factory=time.perf_counter)

    def record_llm_call(
        self,
        *,
        agent: str,
        model: str,
        messages: list[dict[str, Any]],
        latency_ms: float,
        prompt_tokens: int,
        completion_tokens: int,
        cost_usd: float | None,
    ) -> None:
        self.llm_calls.append(
            {
                "agent": agent,
                "model": model,
                "prompt": [{"role": m.get("role"), "content": _clip(m.get("content"))} for m in messages],
                "latency_ms": round(latency_ms, 1),
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "cost_usd": cost_usd,
            }
        )

    def record_tool_call(self, *, name: str, arguments: dict[str, Any], result: Any, latency_ms: float) -> None:
        self.tool_calls.append(
            {"name": name, "arguments": arguments, "result": _clip(str(result)), "latency_ms": round(latency_ms, 1)}
        )

    def record_safety_rejection(self, reason: str) -> None:
        self.safety["flagged"] = True
        self.safety["rejections"].append(reason)

    def record_review_note(self, note: str) -> None:
        self.safety["review_notes"].append(note)

    def record_error(self, error: str) -> None:
        self.errors.append(error)

    def to_metadata(self) -> dict[str, Any]:
        costs = [call["cost_usd"] for call in self.llm_calls if call["cost_usd"] is not None]
        return {
            "trace": {
                "prompt_version": self.prompt_version,
                "llm_calls": self.llm_calls,
                "tool_calls": self.tool_calls,
                "safety": self.safety,
                "errors": self.errors,
                "total_latency_ms": round((time.perf_counter() - self.started_at) * 1000, 1),
                "total_prompt_tokens": sum(call["prompt_tokens"] for call in self.llm_calls),
                "total_completion_tokens": sum(call["completion_tokens"] for call in self.llm_calls),
                "total_cost_usd": round(sum(costs), 6) if costs else None,
            }
        }
