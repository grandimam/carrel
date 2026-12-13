"""Claude through Claude Code: every request runs ``claude -p`` on the reader's sign-in.

Used when ANTHROPIC_API_KEY isn't set (see :mod:`.claude`). Each request is one
``claude -p`` process with Carrel's own system prompt, the reader's Claude Code
customizations turned off (``--safe-mode``), no saved session and only the
built-in tools it names, each allowed without asking. The conversation goes in
on stdin as one prompt; text, tool calls and structured output are read from
``--output-format stream-json``.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import shutil
import tempfile
from collections.abc import AsyncIterator, Callable, Iterable, Sequence
from contextlib import suppress
from pathlib import Path
from typing import Any

from .claude import ClaudeError, Effort
from .config import settings

log = logging.getLogger(__name__)

NOT_INSTALLED = (
    "Carrel reaches Claude through Claude Code, and it isn't installed. Install it from "
    "https://claude.com/claude-code and sign in, or set ANTHROPIC_API_KEY and restart Carrel."
)
NOT_SIGNED_IN = "Claude Code isn't signed in. Run `claude` in a terminal, sign in, then try again."

# Where Claude Code's installers put `claude`. An app opened from Finder has a
# bare PATH, so `which` alone won't find it.
_PLACES = ("~/.local/bin/claude", "~/.claude/local/claude", "/opt/homebrew/bin/claude", "/usr/local/bin/claude")
_LINE_LIMIT = 64 * 1024 * 1024  # one stream-json line carries a whole message
_STRUCTURED = "StructuredOutput"  # the tool Claude Code answers --json-schema with


def _binary() -> str:
    if settings.claude_path:
        return settings.claude_path
    found = shutil.which("claude")
    if found:
        return found
    for place in _PLACES:
        path = Path(place).expanduser()
        if path.is_file() and os.access(path, os.X_OK):
            return str(path)
    raise ClaudeError(NOT_INSTALLED)


def _text(content: str | Iterable[dict[str, Any]]) -> str:
    if isinstance(content, str):
        return content
    return "\n\n".join(block["text"] for block in content if block.get("type", "text") == "text")


def _prompt(messages: list[dict[str, Any]]) -> str:
    """The conversation as one prompt: earlier turns as a transcript, then the newest message."""
    if not messages:
        return ""
    *earlier, last = messages
    if not earlier:
        return _text(last["content"])
    turns = "\n".join(f"<{m['role']}>\n{_text(m['content'])}\n</{m['role']}>" for m in earlier)
    return (
        f"The conversation so far:\n<conversation>\n{turns}\n</conversation>\n\n"
        f"Reply to the user's new message:\n{_text(last['content'])}"
    )


def _failure(result: dict[str, Any]) -> ClaudeError | None:
    """The error a finished run reports, if any, as a message the reader can act on."""
    said = str(result.get("result") or "").strip()
    if result.get("api_error") == "no_credential" or "/login" in said:
        return ClaudeError(NOT_SIGNED_IN)
    if result.get("is_error") or result.get("subtype") != "success":
        detail = said or "; ".join(str(e) for e in result.get("errors") or [])
        return ClaudeError(f"Claude Code: {detail}" if detail else "Claude Code couldn't finish. Try again.")
    if result.get("stop_reason") == "refusal":
        return ClaudeError("Claude declined this request. Try rewording it.")
    return None


async def _feed(stdin: asyncio.StreamWriter, data: bytes) -> None:
    with suppress(BrokenPipeError, ConnectionResetError):
        stdin.write(data)
        await stdin.drain()
        stdin.close()


async def _run(
    *,
    system: str | Iterable[dict[str, Any]],
    prompt: str,
    effort: Effort,
    max_tokens: int,
    tools: Sequence[str] = (),
    schema: dict[str, Any] | None = None,
) -> AsyncIterator[dict[str, Any]]:
    """Run ``claude -p`` once and yield its stream-json messages, the result last.

    Raises :class:`ClaudeError` instead of yielding a failed result. Closing the
    iterator early, or cancelling its task, stops the process.
    """
    binary = _binary()
    workdir = settings.data_dir / "claude"  # empty, so no project settings apply
    workdir.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".md", dir=workdir, delete=False) as file:
        file.write(system if isinstance(system, str) else _text(system))  # too long for argv
    args = ["-p", "--output-format", "stream-json", "--verbose", "--include-partial-messages"]
    args += ["--model", settings.model, "--effort", effort, "--system-prompt-file", file.name]
    args += ["--tools", ",".join(tools), "--permission-mode", "dontAsk", "--safe-mode", "--no-session-persistence"]
    if tools:
        args += ["--allowedTools", ",".join(tools)]
    if schema is not None:
        args += ["--json-schema", json.dumps(schema)]
    env = {**os.environ, "CLAUDE_CODE_MAX_OUTPUT_TOKENS": str(max_tokens)}

    try:
        try:
            proc = await asyncio.create_subprocess_exec(
                binary,
                *args,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=workdir,
                env=env,
                limit=_LINE_LIMIT,
            )
        except OSError as exc:
            raise ClaudeError(NOT_INSTALLED) from exc
        assert proc.stdin and proc.stdout and proc.stderr
        feeding = asyncio.create_task(_feed(proc.stdin, prompt.encode()))
        errors = asyncio.create_task(proc.stderr.read())
        try:
            async for line in proc.stdout:
                try:
                    message = json.loads(line)
                except ValueError:
                    log.warning("claude -p printed a line that isn't JSON: %.200s", line)
                    continue
                finished = message.get("type") == "result"
                if finished and (failure := _failure(message)) is not None:
                    raise failure
                yield message
                if finished:
                    with suppress(TimeoutError):  # let it exit on its own; killed below if not
                        await asyncio.wait_for(proc.wait(), 5)
                    return
            await proc.wait()
            stderr = (await errors).decode(errors="replace").strip()
            log.warning("claude -p exited %s without a result: %s", proc.returncode, stderr[-2000:])
            last = stderr.splitlines()[-1] if stderr else f"exit code {proc.returncode}"
            raise ClaudeError(f"Claude Code stopped without answering ({last}). Try again.")
        finally:
            if proc.returncode is None:
                with suppress(ProcessLookupError):
                    proc.kill()
                await proc.wait()
            feeding.cancel()
            errors.cancel()
    finally:
        Path(file.name).unlink(missing_ok=True)


def _event(message: dict[str, Any]) -> dict[str, Any]:
    """The streamed API event a message carries, for Carrel's own turn only."""
    if message.get("type") != "stream_event" or message.get("parent_tool_use_id"):
        return {}
    return message.get("event") or {}


async def stream_text(
    *,
    system: str | Iterable[dict[str, Any]],
    messages: list[dict[str, Any]],
    effort: Effort,
    max_tokens: int,
) -> AsyncIterator[str]:
    """Yield text as Claude writes it. Raises :class:`ClaudeError` on failure or refusal."""
    async for message in _run(system=system, prompt=_prompt(messages), effort=effort, max_tokens=max_tokens):
        delta = _event(message).get("delta") or {}
        if delta.get("type") == "text_delta":
            yield delta["text"]


async def complete_json(
    *,
    system: str | Iterable[dict[str, Any]],
    messages: list[dict[str, Any]],
    schema: dict[str, Any],
    effort: Effort,
    max_tokens: int,
    on_text: Callable[[str], None] | None = None,
    tools: Sequence[str] = (),
    on_tool: Callable[[str, dict[str, Any]], None] | None = None,
) -> str:
    """Return a JSON document matching ``schema`` (structured output).

    ``on_text`` gets the document so far after each streamed delta. ``tools``
    are Claude Code's built-in tools Claude may use first (``WebSearch``,
    ``WebFetch``); ``on_tool`` gets each call's name and input as it's made.
    """
    text, structured, output = "", False, None
    async for message in _run(
        system=system, prompt=_prompt(messages), effort=effort, max_tokens=max_tokens, tools=tools, schema=schema
    ):
        event = _event(message)
        if event.get("type") == "content_block_start":
            block = event.get("content_block") or {}
            structured = block.get("type") == "tool_use" and block.get("name") == _STRUCTURED
            if structured:
                text = ""  # a retried answer starts over
        elif event.get("type") == "content_block_delta" and structured:
            delta = event.get("delta") or {}
            if delta.get("type") == "input_json_delta":
                text += delta.get("partial_json", "")
                if on_text is not None:
                    on_text(text)
        elif message.get("type") == "assistant" and not message.get("parent_tool_use_id") and on_tool:
            for block in message.get("message", {}).get("content") or []:
                if block.get("type") == "tool_use" and block.get("name") != _STRUCTURED:
                    on_tool(str(block.get("name")), block.get("input") or {})
        elif message.get("type") == "result":
            output = message.get("structured_output")
    if output is None:
        raise ClaudeError("The answer came back without the expected structure. Try again.")
    return json.dumps(output)
