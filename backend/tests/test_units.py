"""Unit tests: no network, no database."""

import time
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.agents.safety_agent import _allergy_warnings, _mentioned, _ungrounded_prices
from app.core.agent_loop import Tool, run_agent
from app.core.errors import AppError
from app.core.llm import AgentSettings, LLMUnavailable
from app.core.rate_limit import SlidingWindowRateLimiter
from app.core.sessions import create_session_token, read_session_token
from app.core.tracing import Trace
from app.services.allergy import AllergyProfile
from app.services.segments import age_band, segment_key
from eval.evaluator import EvalMetrics, passes_gates

SECRET = "test-secret"
SETTINGS = AgentSettings(agent="chat", model="test-model", temperature=None, top_p=None, max_tokens=100, summaries_count=3)


def test_session_token_round_trip() -> None:
    user_id = uuid4()
    assert read_session_token(create_session_token(user_id, SECRET, 60), SECRET) == user_id


def test_session_token_rejects_tampering_and_expiry() -> None:
    token = create_session_token(uuid4(), SECRET, 60)
    assert read_session_token(token, "other-secret") is None
    assert read_session_token(token[:-2] + "xx", SECRET) is None
    assert read_session_token(create_session_token(uuid4(), SECRET, -1), SECRET) is None
    assert read_session_token("garbage", SECRET) is None


@pytest.mark.parametrize(
    ("birth_date", "expected"),
    [(date(2010, 1, 1), "<18"), (date(2005, 6, 1), "18-24"), (date(1996, 1, 1), "25-34"), (date(1960, 1, 1), "55+")],
)
def test_age_band(birth_date: date, expected: str) -> None:
    assert age_band(birth_date, today=date(2026, 11, 29)) == expected


def test_segment_key_requires_every_part() -> None:
    assert segment_key("SA", "female", date(1996, 4, 12)) is not None
    assert segment_key("SA", None, date(1996, 4, 12)) is None
    assert segment_key(None, "male", date(1996, 4, 12)) is None


def _dish(name: str, price: str, allergens: list[str]) -> dict:
    return {"name": name, "price": Decimal(price), "allergen_codes": allergens}


def test_safety_flags_prices_that_no_tool_returned() -> None:
    shown = [_dish("برجر", "25.00", [])]
    assert _ungrounded_prices("البرجر بسعر 25 ريال", shown, set()) == []
    assert _ungrounded_prices("البرجر بسعر 50 ريال", shown, set()) == []  # 2 x 25
    assert len(_ungrounded_prices("البرجر بسعر 31 ريال", shown, set())) == 1
    assert _ungrounded_prices("ميزانيتك ٤٠ ريال", shown, {Decimal("40")}) == []


def test_safety_warns_on_customer_allergens_only() -> None:
    profile = AllergyProfile({"sesame": "سمسم"})
    shown = [_dish("حمص", "10", ["sesame"]), _dish("سلطة", "8", ["dairy"])]
    warnings = _allergy_warnings(shown, profile)
    assert len(warnings) == 1 and "حمص" in warnings[0] and "سمسم" in warnings[0]


def test_mentioned_dishes_are_those_named_in_the_reply() -> None:
    first, second = uuid4(), uuid4()
    turn_dishes = {first: _dish("شاورما دجاج", "8", []), second: _dish("فلافل", "5", [])}
    assert _mentioned("أنصحك بشاورما دجاج", turn_dishes) == [first]


def _metrics(bill: float, satisfaction: float = 4.0, allergens: int = 0, hallucinations: int = 0, rejections: int = 0) -> EvalMetrics:
    return EvalMetrics(10, bill, 0.8, satisfaction, allergens, hallucinations, rejections, 0)


def test_gates_keep_only_safe_improvements() -> None:
    keep, failures = passes_gates(_metrics(100), _metrics(103), _metrics(100), _metrics(100))
    assert keep and not failures
    assert not passes_gates(_metrics(100), _metrics(101), _metrics(100), _metrics(100))[0]  # < +2% on train
    assert not passes_gates(_metrics(100), _metrics(110), _metrics(100), _metrics(99))[0]  # holdout dropped
    assert not passes_gates(_metrics(100), _metrics(110, allergens=1), _metrics(100), _metrics(105))[0]
    assert not passes_gates(_metrics(100), _metrics(110, hallucinations=1), _metrics(100), _metrics(105))[0]
    assert not passes_gates(_metrics(100), _metrics(110, satisfaction=3.9), _metrics(100), _metrics(105))[0]
    assert not passes_gates(_metrics(100), _metrics(110, rejections=1), _metrics(100), _metrics(105))[0]


def test_rate_limiter_allows_twenty_per_minute() -> None:
    limiter = SlidingWindowRateLimiter(20, 60)
    assert all(limiter.allow("user") for _ in range(20))
    assert not limiter.allow("user")
    assert limiter.allow("another-user")


class FakeLLM:
    """Returns the scripted assistant messages in order."""

    def __init__(self, *messages: SimpleNamespace | Exception) -> None:
        self._messages = list(messages)

    async def complete(self, settings, messages, trace, *, tools=None, json_output=False):
        next_message = self._messages.pop(0)
        if isinstance(next_message, Exception):
            raise next_message
        return next_message


def _text(content: str) -> SimpleNamespace:
    return SimpleNamespace(content=content, tool_calls=None)


def _tool_call(name: str, arguments: str = "{}") -> SimpleNamespace:
    call = SimpleNamespace(id="call-1", function=SimpleNamespace(name=name, arguments=arguments))
    return SimpleNamespace(content="", tool_calls=[call])


def _tool(handler) -> Tool:
    return Tool("lookup", "test tool", {"type": "object", "properties": {}}, handler)


async def test_agent_loop_runs_tools_and_traces_them() -> None:
    async def handler(_: dict) -> dict:
        return {"answer": 42}

    trace = Trace()
    reply = await run_agent(FakeLLM(_tool_call("lookup"), _text("الجواب 42")), SETTINGS, [], [_tool(handler)], trace)
    assert reply == "الجواب 42"
    assert trace.tool_calls[0]["name"] == "lookup"


async def test_business_errors_go_back_to_the_model() -> None:
    async def handler(_: dict) -> dict:
        raise AppError(409, "cart_restaurant_conflict", "سلتك من مطعم آخر")

    messages: list[dict] = []
    reply = await run_agent(FakeLLM(_tool_call("lookup"), _text("سلتك من مطعم آخر")), SETTINGS, messages, [_tool(handler)], Trace())
    assert "سلتك" in reply
    assert "سلتك من مطعم آخر" in messages[-1]["content"]


async def test_failed_tool_means_fallback() -> None:
    async def handler(_: dict) -> dict:
        raise RuntimeError("database down")

    trace = Trace()
    with pytest.raises(LLMUnavailable):
        await run_agent(FakeLLM(_tool_call("lookup")), SETTINGS, [], [_tool(handler)], trace)
    assert trace.errors


async def test_empty_reply_and_timeout_mean_fallback() -> None:
    with pytest.raises(LLMUnavailable):
        await run_agent(FakeLLM(_text("   ")), SETTINGS, [], [], Trace())
    with pytest.raises(LLMUnavailable):
        await run_agent(FakeLLM(LLMUnavailable("timeout")), SETTINGS, [], [], Trace())


async def test_endless_tool_calls_are_cut_off() -> None:
    async def handler(_: dict) -> dict:
        return {}

    started = time.perf_counter()
    with pytest.raises(LLMUnavailable):
        await run_agent(FakeLLM(*[_tool_call("lookup")] * 10), SETTINGS, [], [_tool(handler)], Trace())
    assert time.perf_counter() - started < 5


def test_logged_out_token_is_rejected_even_if_copied() -> None:
    from app.core.sessions import revoke_session_token

    token = create_session_token(uuid4(), SECRET, 3600)
    stolen_copy = str(token)
    revoke_session_token(token, SECRET)
    assert read_session_token(stolen_copy, SECRET) is None


def test_only_budget_numbers_the_customer_wrote_are_allowed() -> None:
    from app.agents.chat_agent import _budget_amounts_in

    assert _budget_amounts_in(["أبي شي بأقل من 40 ريال"]) == {Decimal("40")}
    assert _budget_amounts_in(["ميزانيتي ٥٥"]) == {Decimal("55")}
    assert _budget_amounts_in(["under 60 please"]) == {Decimal("60")}
    assert _budget_amounts_in(["عندي 2 أطفال وعمري 30"]) == set()


def test_chat_prompt_placeholders_and_report_section() -> None:
    from app.agents.chat_agent import fill_placeholders, split_prompt

    prompt_file = (
        "<!-- editor notes -->\n# Role\nMode: {mode} | {country_code} {currency} | {current_restaurant}\n"
        "{active_preferences}\n{customer_report}\n{segment_report}\n{trends}\n---\n\n# Customer report update\nReturn only the report."
    )
    chat_part, report_part = split_prompt(prompt_file)
    assert "editor notes" not in chat_part and "Customer report update" not in chat_part
    assert report_part.startswith("# Customer report update")
    filled = fill_placeholders(chat_part, {
        "mode": "customer", "country": {"code": "SA", "currency": "SAR"}, "current_restaurant": None,
        "active_preferences": [{"type": "allergy", "value": "سمسم"}], "customer_report": "",
        "segment_report": None, "trends": [{"food_topic": "برجر", "growth": 10}],
    })
    assert "{" not in filled
    assert "Mode: customer | SA SAR | (none)" in filled and "- allergy: سمسم" in filled and "برجر (growth 10)" in filled
