"""Claude access shared by the domains: streamed text, JSON output, a tool loop.

Each domain keeps its own prompts (``books/research.py``, ``books/outline.py``,
``topics/writer.py``, ``threads/tutor.py``) and calls :func:`stream_text` or
:func:`complete_json`, which reach Claude one of two ways:

- With ANTHROPIC_API_KEY set, through the Claude API with that key. Every
  request opts into server-side refusal fallback, so a request a safety
  classifier declines is re-run on Anthropic's recommended fallback model.
  Research runs its own tool loop on :func:`message` and :func:`echo`.
- Otherwise through Claude Code (``claude -p``) on the reader's own sign-in;
  see :mod:`.claude_code`.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Callable, Iterable
from contextlib import asynccontextmanager
from typing import Any, Literal

import anthropic

from .config import settings

log = logging.getLogger(__name__)

Effort = Literal["low", "medium", "high", "xhigh", "max"]

FALLBACK_BETA = "server-side-fallback-2026-07-01"

KEY_REJECTED = (
    "Claude didn't accept ANTHROPIC_API_KEY. Fix the key, or unset it to use Claude Code, "
    "then restart Carrel."
)


class ClaudeError(Exception):
    """A failure worth showing to the reader as-is."""


def uses_api() -> bool:
    """Whether requests go to the Claude API with a key, not through Claude Code."""
    return bool(settings.api_key)


_client: anthropic.AsyncAnthropic | None = None


def client() -> anthropic.AsyncAnthropic:
    global _client
    if _client is None:
        # The key only: no other credentials the SDK would otherwise look for.
        _client = anthropic.AsyncAnthropic(api_key=settings.api_key)
    return _client


def _request(
    *,
    system: str | Iterable[dict[str, Any]],
    messages: list[dict[str, Any]],
    effort: Effort,
    max_tokens: int,
    output_format: dict[str, Any] | None = None,
    cache: bool = False,
    tools: list[dict[str, Any]] | None = None,
    container: str | None = None,
) -> dict[str, Any]:
    output_config: dict[str, Any] = {"effort": effort}
    if output_format is not None:
        output_config["format"] = output_format
    params: dict[str, Any] = {
        "model": settings.model,
        "max_tokens": max_tokens,
        "system": system,
        "messages": messages,
        "output_config": output_config,
        "betas": [FALLBACK_BETA],
        "fallbacks": "default",
    }
    if cache:
        params["cache_control"] = {"type": "ephemeral"}
    if tools:
        params["tools"] = tools
    if container:
        params["container"] = container
    return params


def _translate(exc: Exception) -> ClaudeError:
    """Map SDK errors, most specific first, to a message the reader can act on."""
    if isinstance(exc, anthropic.AuthenticationError):
        return ClaudeError(KEY_REJECTED)
    if isinstance(exc, anthropic.PermissionDeniedError):
        return ClaudeError(f"Your Claude account can't use {settings.model}.")
    if isinstance(exc, anthropic.NotFoundError):
        return ClaudeError(f"Model {settings.model} wasn't found. Check CARREL_MODEL.")
    if isinstance(exc, anthropic.RateLimitError):
        return ClaudeError("Claude is rate-limited right now. Try again in a minute.")
    if isinstance(exc, anthropic.BadRequestError):
        if "credit balance" in exc.message.lower():
            return ClaudeError("Your Claude Console organization is out of API credits.")
        return ClaudeError(f"Claude rejected the request: {exc.message}")
    if isinstance(exc, anthropic.APIStatusError):
        return ClaudeError(f"Claude had a problem ({exc.status_code}). Try again.")
    if isinstance(exc, anthropic.APIConnectionError):
        return ClaudeError("Can't reach Claude. Check your connection and try again.")
    if isinstance(exc, anthropic.AnthropicError):
        return ClaudeError(f"Claude request failed: {exc}")
    raise exc


@asynccontextmanager
async def _stream(params: dict[str, Any]) -> AsyncIterator[Any]:
    """A streamed request, with SDK errors turned into :class:`ClaudeError`."""
    try:
        async with client().beta.messages.stream(**params) as stream:
            yield stream
    except anthropic.AnthropicError as exc:
        raise _translate(exc) from exc


def _check_stop(message: Any) -> None:
    if message.stop_reason == "refusal":
        # The whole fallback chain declined; any partial text is discarded by the caller.
        raise ClaudeError("Claude declined this request. Try rewording it.")
    if message.stop_reason == "max_tokens":
        log.warning("response hit max_tokens (%s output tokens)", message.usage.output_tokens)


async def stream_text(
    *,
    system: str | Iterable[dict[str, Any]],
    messages: list[dict[str, Any]],
    effort: Effort,
    max_tokens: int,
    cache: bool = False,
) -> AsyncIterator[str]:
    """Yield text as Claude writes it. Raises :class:`ClaudeError` on failure or refusal."""
    if not uses_api():
        from . import claude_code  # it imports this module

        async for text in claude_code.stream_text(
            system=system, messages=messages, effort=effort, max_tokens=max_tokens
        ):
            yield text
        return
    params = _request(
        system=system, messages=messages, effort=effort, max_tokens=max_tokens, cache=cache
    )
    async with _stream(params) as stream:
        async for text in stream.text_stream:
            yield text
        final = await stream.get_final_message()
    _check_stop(final)


async def complete_json(
    *,
    system: str | Iterable[dict[str, Any]],
    messages: list[dict[str, Any]],
    schema: dict[str, Any],
    effort: Effort,
    max_tokens: int,
    on_text: Callable[[str], None] | None = None,
) -> str:
    """Return a JSON document matching ``schema`` (structured output).

    ``on_text`` gets the text so far after each streamed delta, for showing a
    partial result. After a mid-stream fallback the next model continues the
    same text, so the deltas always concatenate into one document.
    """
    if not uses_api():
        from . import claude_code  # it imports this module

        return await claude_code.complete_json(
            system=system, messages=messages, schema=schema, effort=effort, max_tokens=max_tokens, on_text=on_text
        )
    params = _request(
        system=system,
        messages=messages,
        effort=effort,
        max_tokens=max_tokens,
        output_format={"type": "json_schema", "schema": schema},
    )
    text = ""
    # Streamed so a long answer can't hit the SDK's HTTP timeout.
    async with _stream(params) as stream:
        async for event in stream:
            if event.type == "text":
                text += event.text
                if on_text is not None:
                    on_text(text)
        final = await stream.get_final_message()
    _check_stop(final)
    if final.stop_reason == "max_tokens":
        raise ClaudeError("The answer was cut off before it finished. Try again.")
    return "".join(block.text for block in final.content if block.type == "text")


async def message(
    *,
    system: str | Iterable[dict[str, Any]],
    messages: list[dict[str, Any]],
    effort: Effort,
    max_tokens: int,
    tools: list[dict[str, Any]] | None = None,
    container: str | None = None,
    cache: bool = False,
    on_block: Callable[[Any], None] | None = None,
) -> Any:
    """One streamed API request; returns the final message. For tool loops.

    ``on_block`` gets each content block as it completes (a search query, a
    fetch, a tool call), so callers can report progress before the turn ends.
    """
    params = _request(
        system=system,
        messages=messages,
        effort=effort,
        max_tokens=max_tokens,
        cache=cache,
        tools=tools,
        container=container,
    )
    async with _stream(params) as stream:
        async for event in stream:
            if event.type == "content_block_stop" and on_block is not None:
                on_block(event.content_block)
        final = await stream.get_final_message()
    _check_stop(final)
    return final


# Blocks that may be sent back from before a fallback boundary.
_ECHO_BEFORE_FALLBACK = {"text", "server_tool_use", "web_search_tool_result", "web_fetch_tool_result", "fallback"}


def echo(content: list[Any]) -> list[dict[str, Any]]:
    """An assistant turn as it must be sent back on the next request.

    After a mid-output refusal fallback, the declined attempt's thinking, tool
    calls and unanswered server tool calls (everything before the last
    ``fallback`` block that isn't text or a paired server tool call) are left
    out. The fallback block itself stays where it was.
    """
    blocks = [block.to_dict() for block in content]
    for block in blocks:
        block.pop("parsed_output", None)
    boundary = max((i for i, b in enumerate(blocks) if b["type"] == "fallback"), default=-1)
    if boundary < 0:
        return blocks
    answered = {b.get("tool_use_id") for b in blocks if b["type"].endswith("_tool_result")}
    kept = []
    for i, block in enumerate(blocks):
        if i < boundary:
            if block["type"] not in _ECHO_BEFORE_FALLBACK:
                continue
            if block["type"] == "server_tool_use" and block["id"] not in answered:
                continue
        kept.append(block)
    return kept
