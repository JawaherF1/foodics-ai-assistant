from datetime import datetime

from app.core.database import Executor, Row


class TraceRepo:
    """Read-only aggregates over the traces stored in messages.metadata."""

    def __init__(self, executor: Executor) -> None:
        self._executor = executor

    async def summary(self, since: datetime) -> Row:
        return await self._executor.fetch_one(
            """
            with traced as (
                select m.metadata->'trace' as trace, coalesce((m.metadata->>'is_fallback')::boolean, false) as is_fallback
                from messages m join conversations c on c.id = m.conversation_id
                where m.role = 'assistant' and m.created_at >= %s and m.metadata ? 'trace' and c.agent = 'chat'
            )
            select count(*) as replies,
                   round(avg((trace->>'total_latency_ms')::numeric)) as avg_latency_ms,
                   round(percentile_cont(0.95) within group (order by (trace->>'total_latency_ms')::numeric)) as p95_latency_ms,
                   coalesce(sum((trace->>'total_prompt_tokens')::bigint), 0) as prompt_tokens,
                   coalesce(sum((trace->>'total_completion_tokens')::bigint), 0) as completion_tokens,
                   round(coalesce(sum((trace->>'total_cost_usd')::numeric), 0), 4) as cost_usd,
                   count(*) filter (where (trace->'safety'->>'flagged')::boolean) as safety_flagged_replies,
                   coalesce(sum(jsonb_array_length(trace->'safety'->'rejections')), 0) as safety_rejections,
                   count(*) filter (where jsonb_array_length(trace->'errors') > 0) as replies_with_errors,
                   count(*) filter (where is_fallback) as fallback_replies
            from traced
            """,
            (since,),
        )

    async def daily(self, since: datetime) -> list[Row]:
        return await self._executor.fetch_all(
            """
            select date_trunc('day', m.created_at)::date as day,
                   count(*) as replies,
                   round(avg((m.metadata->'trace'->>'total_latency_ms')::numeric)) as avg_latency_ms,
                   round(coalesce(sum((m.metadata->'trace'->>'total_cost_usd')::numeric), 0), 4) as cost_usd,
                   coalesce(sum(jsonb_array_length(m.metadata->'trace'->'safety'->'rejections')), 0) as safety_rejections,
                   count(*) filter (where jsonb_array_length(m.metadata->'trace'->'errors') > 0) as errors
            from messages m join conversations c on c.id = m.conversation_id
            where m.role = 'assistant' and m.created_at >= %s and m.metadata ? 'trace' and c.agent = 'chat'
            group by 1 order by 1
            """,
            (since,),
        )

    async def business(self, since: datetime) -> list[Row]:
        return await self._executor.fetch_all(
            """
            select o.currency, count(*) as orders, round(avg(o.total), 2) as average_bill, sum(o.total) as revenue
            from orders o
            where o.status <> 'cart' and o.placed_at >= %s
            group by o.currency order by o.currency
            """,
            (since,),
        )

    async def failed_conversation_material(self, since: datetime, limit: int) -> list[Row]:
        """Real (non-eval) conversations with a fallback reply or a safety rejection, with only the
        non-identifying facts needed to replay them as anonymized train cases."""
        return await self._executor.fetch_all(
            """
            select c.id as conversation_id, co.code as country_code, u.gender, u.birth_date,
                   (select m.content from messages m where m.conversation_id = c.id and m.role = 'user'
                    order by m.created_at limit 1) as first_message,
                   coalesce((select array_agg(distinct a.code) from user_preferences p join allergens a on a.id = p.allergen_id
                             where p.user_id = u.id and p.is_active and p.type = 'allergy'), '{}') as allergen_codes
            from conversations c
            join users u on u.id = c.user_id
            join countries co on co.id = u.country_id
            where c.agent = 'chat' and c.created_at >= %s and u.role = 'customer'
              and u.email not like '%%@eval.local'
              and exists (select 1 from messages m where m.conversation_id = c.id and m.role = 'assistant'
                          and ((m.metadata->>'is_fallback')::boolean
                               or jsonb_array_length(m.metadata->'trace'->'safety'->'rejections') > 0))
            order by c.created_at desc
            limit %s
            """,
            (since, limit),
        )
