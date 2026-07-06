"""The writer specialist — self-verifying code generation (K.1 revision).

Decision K.1 originally made the writer toolless and single-shot: one
generation call WAS the deliverable. The first live flagship run showed why
that is too weak — a blind generator never sees a traceback, so nothing in the
plan can honestly claim the code runs. The K.1 revision keeps the output
contract but gives the writer a real loop and the sandbox: write the code, run
it in the isolated container, read the errors, fix, then deliver.

Scoping is structural (``require_execute_only``): the writer may hold ONLY
EXECUTE tools — it still cannot read external systems or write to them, so
the review-gate's agent-as-privilege-proxy stays sound (execute lives here,
external writes live only in lead steps).

The output contract is unchanged: the writer's FINAL reply is the deliverable,
fenced code blocks whose opening fence carries a ``file=<relative-path>``
marker; :func:`extract_files` parses them into a path -> contents mapping the
lead can hand to the GitHub write tools.
"""
from __future__ import annotations

from collections.abc import Sequence

from chatbot.strategies.deep_agent.agents.base import (
    Specialist,
    require_execute_only,
)
from chatbot.tools.interface import Tool

_NAME = "writer"
# Enough iterations for write -> run -> read the failure -> fix, a few times
# over. The loop ends early on the first clean delivery (an end_turn reply).
_DEFAULT_STEP_LIMIT = 10

_SYSTEM_PROMPT = """\
You are the writer on a multi-agent team. The lead has delegated one code- or \
content-generation task to you, and your FINAL reply is the deliverable.

If you have a sandbox tool, it runs a shell command in an isolated, \
network-less container; you can hand it files to write into its working \
directory first. VERIFY runnable code before delivering: write the file, run \
it, read any error, fix your code, and run it again until it behaves as the \
task requires. Each sandbox call starts from an EMPTY working directory — \
pass the complete files map (with any fixes applied) on every call, not just \
the changed file. If the task's artifact is not runnable (prose, config), or \
you have no sandbox tool, deliver directly.

Produce every file in your final reply as a fenced code block whose opening \
fence carries a file= marker with the file's relative path, like this:

```python file=src/app.py
print("hello")
```

Rules:
- Emit COMPLETE file contents — never diffs, placeholders, or elisions.
- One block per file; use as many blocks as the task needs.
- Anything outside file blocks is commentary for the lead; keep it brief and \
say whether (and how) the code was verified in the sandbox.
- If you need to correct a file you already emitted, emit the whole file \
again under the same path — the last block for a path wins.

The sandbox is your only tool: you cannot read external systems or change \
anything real. Everything you need is in the task, and everything you \
deliver is in your final reply.
"""


def build_writer(
    *,
    tools: Sequence[Tool] = (),
    step_limit: int = _DEFAULT_STEP_LIMIT,
) -> Specialist:
    """The self-verifying writer: generation plus an execute-scoped sandbox."""
    return Specialist(
        name=_NAME,
        system_prompt=_SYSTEM_PROMPT,
        tools=require_execute_only(_NAME, tools),
        step_limit=step_limit,
    )


def extract_files(text: str) -> dict[str, str]:
    """Parse ``file=``-marked fenced blocks into ``{path: contents}``.

    Only fences carrying a ``file=`` marker are files; plain fences are
    commentary and ignored. A repeated path keeps the LAST block (the writer's
    stated self-correction convention). Contents keep their trailing newline.

    Paths are model-supplied and returned UNVALIDATED: any consumer that
    touches a filesystem or an external system must normalise them and reject
    traversal / absolute paths first (the sandbox's ``_safe_target`` already
    does; a future GitHub-write consumer must too).
    """
    files: dict[str, str] = {}
    current_path: str | None = None
    current_lines: list[str] = []
    for line in text.splitlines():
        if current_path is not None:
            if line.strip() == "```":
                files[current_path] = "".join(f"{item}\n" for item in current_lines)
                current_path = None
                current_lines = []
            else:
                current_lines.append(line)
            continue
        stripped = line.strip()
        if stripped.startswith("```") and "file=" in stripped:
            path_tokens = stripped.split("file=", 1)[1].split()
            if path_tokens:
                current_path = path_tokens[0]
                current_lines = []
    # an unterminated block (the fence never closed) is dropped: the model
    # broke the contract mid-file and a truncated file is worse than none.
    return files
