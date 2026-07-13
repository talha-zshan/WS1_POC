#!/usr/bin/env python3
"""WS1 POC – project summary demo.

Self-contained script (standard-library only).
Run: python demos/ws1_project_summary.py
"""

from __future__ import annotations


def main() -> None:
    summary: dict[str, object] = {
        "project": "WS1 POC (Workstream 1 Proof-of-Concept)",
        "description": (
            "A multi-strategy AI chatbot engine that routes every request "
            "through one of three execution strategies depending on task "
            "complexity and latency requirements."
        ),
        "language": "Python",
        "default_branch": "main",
        "top_level_package": "chatbot/",
        "strategies": ["fast", "react", "deep_agent"],
        "key_subsystems": [
            "core (pipeline, router, classifier, conversation agent)",
            "skills (composer, fragment, ingest, registry)",
            "tools (GitHub read/write via MCP, Jira stub, sandbox executor)",
            "tracing (trace schema, store, hashing, formatting)",
            "models / pricing (client, resolver, pricing config)",
            "validation (input, paths, plan, route)",
        ],
        "configuration": [
            "config/models.yaml",
            "config/pricing.yaml",
            "config/settings.py",
            ".env.example  (environment variables / API keys)",
        ],
        "demos": {
            "location": "demos/",
            "scripts": [
                "run_flagship.py  – deep-agent (flagship) mode",
                "run_fast.py      – fast strategy",
                "run_spine.py     – routing backbone (spine) mode",
                "chat.py          – interactive chat",
                "show_traces.py   – display stored traces",
                "add_user_skill.py – add a skill to a user profile",
                "reset_data.py    – reset stored data",
            ],
        },
        "documentation": {
            "source": "docs/  (ARCHITECTURE.md, TRACING.md, TRACE_SCHEMA.md, PHASE_PLAN.md)",
            "rendered": "site/  (12-chapter HTML guide, chapters 01-Overview → 12-Roadmap)",
        },
        "tests": "tests/  (unit, integration, e2e sub-suites)",
        "sandbox": "sandbox/Dockerfile  (containerised run environment)",
    }

    _print_summary(summary)


def _print_summary(s: dict[str, object]) -> None:
    _header("WS1 POC — Project Summary")

    _field("Project", s["project"])
    _field("Description", s["description"])
    _field("Language", s["language"])
    _field("Default branch", s["default_branch"])
    _field("Top-level package", s["top_level_package"])

    _section("Strategies")
    for strategy in s["strategies"]:  # type: ignore[union-attr]
        print(f"   • {strategy}")

    _section("Key Subsystems")
    for subsystem in s["key_subsystems"]:  # type: ignore[union-attr]
        print(f"   • {subsystem}")

    _section("Configuration Files")
    for cfg in s["configuration"]:  # type: ignore[union-attr]
        print(f"   • {cfg}")

    demos = s["demos"]  # type: ignore[index]
    _section(f"Demo Scripts  ({demos['location']})")
    for script in demos["scripts"]:
        print(f"   • {script}")

    docs = s["documentation"]  # type: ignore[index]
    _section("Documentation")
    _field("  Source", docs["source"])
    _field("  Rendered", docs["rendered"])

    _field("Tests", s["tests"])
    _field("Sandbox", s["sandbox"])

    print()
    print("─" * 60)
    print("Run any demo:  python demos/<script>.py")
    print("─" * 60)


def _header(title: str) -> None:
    bar = "═" * 60
    print()
    print(bar)
    print(f"  {title}")
    print(bar)


def _section(title: str) -> None:
    print()
    print(f"  {title}:")


def _field(label: str, value: object) -> None:
    print(f"  {label}: {value}")


if __name__ == "__main__":
    main()
