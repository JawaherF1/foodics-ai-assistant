from app.core.database import Executor
from app.core.llm import AgentSettings
from app.repositories.settings_repo import SettingsRepo


class AgentSettingsMissing(Exception):
    pass


async def load_agent_settings(executor: Executor, agent: str) -> AgentSettings:
    """Read at run time on every call, so admin changes apply without a redeploy."""
    row = await SettingsRepo(executor).get(agent)
    if row is None:
        raise AgentSettingsMissing(agent)
    return AgentSettings(
        agent=row["agent"],
        model=row["model"],
        temperature=row["temperature"],
        top_p=row["top_p"],
        max_tokens=row["max_tokens"],
        summaries_count=row["summaries_count"],
    )
