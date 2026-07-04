"""The writer specialist — code generation as pure LLM output (block 4d).

Decision K.1: ``code_generator`` is NOT a tool or module — it IS the writer's
LLM output. The writer therefore gets no tools and a step limit of 1: one
generation call is the whole loop. It never executes what it writes (that is
the sandbox's job, invoked by the lead) and never touches an external system.

The output contract is fenced code blocks whose opening fence carries a
``file=<relative-path>`` marker; :func:`extract_files` parses them into a
path -> contents mapping the lead can hand to the sandbox or the GitHub write
tool.
"""
from __future__ import annotations

from chatbot.strategies.deep_agent.agents.base import Specialist

_NAME = "writer"
# One pure-generation call is the whole writer loop (Decision K.1): it has no
# tools, so nothing more could happen in later iterations anyway.
_SINGLE_SHOT = 1

_SYSTEM_PROMPT = """\
You are the writer on a multi-agent team. The lead has delegated one code- or \
content-generation task to you, and your reply IS the deliverable.

Produce every file as a fenced code block whose opening fence carries a \
file= marker with the file's relative path, like this:

```python file=src/app.py
print("hello")
```

Rules:
- Emit COMPLETE file contents — never diffs, placeholders, or elisions.
- One block per file; use as many blocks as the task needs.
- Anything outside file blocks is commentary for the lead; keep it brief.
- If you need to correct a file you already emitted, emit the whole file \
again under the same path — the last block for a path wins.

You cannot read external systems, run code, or take any action: everything \
you need is in the task, and everything you produce is in your reply.
"""


def build_writer(*, step_limit: int = _SINGLE_SHOT) -> Specialist:
    """The toolless, single-shot writer (its LLM output is the generator)."""
    return Specialist(
        name=_NAME,
        system_prompt=_SYSTEM_PROMPT,
        tools=(),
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
