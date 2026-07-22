"""Production wiring for the WS1 web UI — the uvicorn entrypoint.

    uvicorn chatbot.web.server:app

Kept separate from ``chatbot/web/app.py`` (the pure, injectable ``create_app``
factory) so that importing the factory in unit tests never triggers settings
loading or pipeline construction — this module is the only one that reads
``config.settings`` and builds the real pipeline + stores, exactly as
``demos/chat.py`` does.
"""
from __future__ import annotations

from fastapi import FastAPI

from chatbot.core.conversation_store import ConversationStore
from chatbot.core.pipeline import build_pipeline
from chatbot.models.client import AnthropicLLMClient
from chatbot.models.resolver import ModelResolver
from chatbot.skills.describe import generate_description
from chatbot.skills.registry import SkillRegistry
from chatbot.skills.store_interface import LocalSkillStore
from chatbot.strategies.deep_agent.plan_store import PlanStore
from chatbot.tools.jira_real import build_jira_source
from chatbot.tracing.schema import Principal
from chatbot.web.app import create_app
from chatbot.web.chat import ChatService
from chatbot.web.conversations import ConversationService
from chatbot.web.skills import SkillService
from config.settings import ROOT_DIR, settings

# A single fixed principal for the POC UI (the demo user), mirroring demos/chat.py.
_DEMO_PRINCIPAL = Principal(
    user_id="u-demo",
    org_id="org-demo",
    team_id="team-demo",
    roles=("analyst",),
    session_id="sess-web",
)


def build_web_app() -> FastAPI:
    # Share one skill registry between the pipeline and (later) skill views, as
    # demos/chat.py does. The ChatService reads the same conversation/plan dirs
    # the pipeline writes, so its post-turn reload sees the pipeline's state.
    skills = SkillRegistry.with_defaults(LocalSkillStore(settings.user_skills_dir))
    if settings.live_external_tools:
        # The showcase path: the GitHub MCP subprocess reads the PAT from the
        # process env, so lift it from .env first (never printed). Off by
        # default, so the default server never touches .env for the PAT.
        from chatbot.tools.github_mcp import load_pat_from_dotenv

        load_pat_from_dotenv(ROOT_DIR)
    # One Jira source, both consumers (Decision D14): real when configured, else
    # the canned stub. Passed to the pipeline (agent tool) AND create_app (board).
    jira_source = build_jira_source(
        use_real=settings.use_real_jira,
        base_url=settings.jira_base_url,
        email=settings.jira_email,
        api_token=settings.jira_api_token,
        project_key=settings.jira_project_key,
    )
    pipeline = build_pipeline(
        settings,
        skill_registry=skills,
        live_external_tools=settings.live_external_tools,
        jira_source=jira_source,
    )
    # One conversation store + one plan store, shared by the chat turn (writer)
    # and the read-only recents/history projection (so a reopened paused
    # conversation resolves the same plan the live turn would).
    conversation_store = ConversationStore(settings.conversations_dir)
    plan_store = PlanStore(settings.plans_dir)
    chat_service = ChatService(
        pipeline=pipeline,
        conversation_store=conversation_store,
        plan_store=plan_store,
        principal=_DEMO_PRINCIPAL,
    )
    conversation_service = ConversationService(
        store=conversation_store, plan_store=plan_store
    )
    # Skill authoring writes into the SAME local user-skill store the pipeline
    # reads, for the SAME demo user — so a skill added in the UI shapes the
    # demo user's next request. A blank description is generated at authoring
    # time (D13) with the cheap system-default model.
    describe_model = ModelResolver.from_file().system_default
    describe_llm = AnthropicLLMClient(api_key=settings.anthropic_api_key)

    def _describe(name: str, body: str) -> str:
        return generate_description(
            describe_llm, model_id=describe_model, name=name, body=body
        )

    skill_service = SkillService(
        store_root=settings.user_skills_dir,
        user_id=_DEMO_PRINCIPAL.user_id,
        describe=_describe,
    )
    return create_app(
        chat_service=chat_service,
        jira_source=jira_source,
        skill_service=skill_service,
        conversation_service=conversation_service,
    )


app = build_web_app()
