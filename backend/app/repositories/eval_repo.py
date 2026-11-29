from app.core.database import Executor

EVAL_EMAIL_DOMAIN = "@eval.local"


class EvalRepo:
    """The only place rows are deleted: resetting the simulated customers used by the evaluator."""

    def __init__(self, executor: Executor) -> None:
        self._executor = executor

    async def delete_eval_users(self) -> int:
        pattern = "%" + EVAL_EMAIL_DOMAIN
        await self._executor.execute(
            "delete from orders where user_id in (select id from users where email like %s)", (pattern,)
        )
        return await self._executor.execute("delete from users where email like %s", (pattern,))
