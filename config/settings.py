"""
WS1 configuration — loaded from environment + .env file.
All limits and paths live here; nothing is hardcoded elsewhere.
"""
from pathlib import Path

from pydantic_settings import BaseSettings

ROOT_DIR = Path(__file__).parent.parent


class Settings(BaseSettings):
    # Anthropic
    anthropic_api_key: str

    # Limits (PRD open items — defaults safe for POC)
    react_step_limit: int = 10           # [OPEN item 2]
    fix_verify_cap: int = 5              # [OPEN item 3]
    # Router: below this classifier confidence, ask the user to clarify [Decision J]
    low_confidence_threshold: float = 0.6
    attachment_max_bytes: int = 10 * 1024 * 1024  # 10 MB

    # Storage paths (flat JSON for POC — PRD §14)
    data_dir: Path = ROOT_DIR / "data"
    conversations_dir: Path = ROOT_DIR / "data" / "conversations"
    plans_dir: Path = ROOT_DIR / "data" / "plans"
    traces_dir: Path = ROOT_DIR / "data" / "traces"
    blobs_dir: Path = ROOT_DIR / "data" / "traces" / "blobs"

    # Local user-skill store (source-agnostic — PRD §11.2, Decision A). Keyed by
    # user_id: <user_skills_dir>/<user_id>/*.md, read fresh at each request.
    user_skills_dir: Path = ROOT_DIR / "data" / "user_skills"

    # Reserved for a future remote skill source (e.g. a repo / service) behind the
    # same source-agnostic interface — unused in the POC (local store only).
    skills_store_url: str = ""
    skills_store_token: str = ""

    # Sandbox
    sandbox_image: str = "ws1-sandbox:latest"

    # Showcase / flagship: build the pipeline with the REAL external tools (WS1's
    # own GitHub MCP server + Docker sandbox + the three gated GitHub writes).
    # OFF by default so the default server, units, and CLI stay fully offline and
    # the read-only invariant holds (actions_taken == []). Set
    # LIVE_EXTERNAL_TOOLS=true (env/.env) to run the deep-agent showcase.
    live_external_tools: bool = False

    # Real Jira (optional). When use_real_jira is True AND all four fields below
    # are set, the board tab and the agent's jira_search_issues tool read a real
    # Jira Cloud site instead of the canned stub — one RealJiraSource, both
    # consumers. Off by default so the POC runs offline with no Jira account.
    # An API token is created at id.atlassian.com/manage-profile/security/api-tokens.
    use_real_jira: bool = False
    jira_base_url: str = ""       # e.g. https://yoursite.atlassian.net
    jira_email: str = ""          # the Atlassian account email (Basic-auth user)
    jira_api_token: str = ""      # the API token (Basic-auth password) — never logged
    jira_project_key: str = ""    # the project whose issues fill the board, e.g. FOO

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        # .env also holds secrets for tools WS1 itself doesn't consume (e.g. the
        # GitHub PAT the MCP integration tests export). Ignore unknown keys —
        # under the default "forbid", pydantic rejects them AND echoes the
        # secret's value into the validation error. Accepted trade-off: a typo
        # in a WS1-owned setting name is now silently ignored (the default
        # value applies) instead of raising at startup.
        extra = "ignore"


settings = Settings()  # type: ignore[call-arg]
