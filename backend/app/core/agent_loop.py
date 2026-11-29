import json
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from app.core.errors import AppError
from app.core.llm import AgentSettings, LLMClient, LLMUnavailable
from app.core.tracing import Trace

logger = logging.getLogger(__name__)

MAX_TOOL_ROUNDS = 6


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]
    handler: Callable[[dict[str, Any]], Awaitable[Any]]

    def schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {"name": self.name, "description": self.description, "parameters": self.parameters},
        }


def _to_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


async def _run_tool(tool: Tool, raw_arguments: str, trace: Trace) -> str:
    started = time.perf_counter()
    try:
        arguments = json.loads(raw_arguments or "{}")
    except json.JSONDecodeError:
        arguments = {}
        result: Any = {"error": "invalid JSON arguments"}
    else:
        try:
            result = await tool.handler(arguments)
        except AppError as error:
            # An expected business outcome (e.g. cart from another restaurant): the model explains it.
            result = {"error": error.message}
        except Exception as error:
            logger.exception("Tool %s failed", tool.name)
            trace.record_tool_call(
                name=tool.name, arguments=arguments, result=f"FAILED: {type(error).__name__}",
                latency_ms=(time.perf_counter() - started) * 1000,
            )
            trace.record_error(f"tool {tool.name} failed")
            raise LLMUnavailable(f"tool {tool.name} failed") from error
    trace.record_tool_call(
        name=tool.name, arguments=arguments, result=result, latency_ms=(time.perf_counter() - started) * 1000
    )
    return _to_json(result)


async def run_agent(
    llm: LLMClient,
    settings: AgentSettings,
    messages: list[dict[str, Any]],
    tools: list[Tool],
    trace: Trace,
) -> str:
    """Model <-> tools loop. Returns the final text; raises LLMUnavailable for the fallback path."""
    tools_by_name = {tool.name: tool for tool in tools}
    for _ in range(MAX_TOOL_ROUNDS):
        message = await llm.complete(settings, messages, trace, tools=[tool.schema() for tool in tools] or None)
        if not message.tool_calls:
            if not message.content or not message.content.strip():
                trace.record_error(f"{settings.agent}: empty reply")
                raise LLMUnavailable("empty reply")
            return message.content.strip()

        messages.append(
            {
                "role": "assistant",
                "content": message.content or "",
                "tool_calls": [
                    {"id": call.id, "type": "function",
                     "function": {"name": call.function.name, "arguments": call.function.arguments}}
                    for call in message.tool_calls
                ],
            }
        )
        for call in message.tool_calls:
            tool = tools_by_name.get(call.function.name)
            content = (
                await _run_tool(tool, call.function.arguments, trace)
                if tool
                else _to_json({"error": f"unknown tool {call.function.name}"})
            )
            messages.append({"role": "tool", "tool_call_id": call.id, "content": content})

    trace.record_error(f"{settings.agent}: exceeded {MAX_TOOL_ROUNDS} tool rounds")
    raise LLMUnavailable("too many tool rounds")
