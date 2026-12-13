"""API flows end to end, with Claude replaced by canned answers."""

from __future__ import annotations

import asyncio
import json
import sys
import time
from collections.abc import AsyncIterator, Callable, Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from carrel.app import create_app
from carrel.books import outline, research
from carrel.books.research import Found
from carrel.books.schemas import BookInputs, Outline, OutlinePart, OutlineTopic
from carrel.core import claude, claude_code
from carrel.core.claude import ClaudeError
from carrel.core.config import settings
from carrel.threads import tutor
from carrel.topics import writer

PROPOSAL = Outline(
    title="Bread baking",
    description="From flour and water to a reliable sourdough loaf.",
    parts=[
        OutlinePart(title="Basics", topics=[
            OutlineTopic(title="Flour and water", brief="What gluten is."),
            OutlineTopic(title="Fermentation", brief="Yeast, time and temperature."),
        ]),
        OutlinePart(title="Sourdough", topics=[OutlineTopic(title="Starters", brief="Keeping a culture alive.")]),
    ],
)

INPUTS = {
    "area": "Baking bread at home",
    "goal": "Bake sourdough",
    "known": "I can follow a recipe.",
    "depth": "overview",
    "search_web": True,
    "sources": [{"kind": "book", "title": "Flour Water Salt Yeast"}],
}


async def fake_research(inputs, own, hooks) -> None:
    hooks.understood("Making bread by hand, for a home baker.")
    hooks.searching("best sourdough books")
    every = hooks.found([Found(kind="write-up", title="The Perfect Loaf", author="Maurizio Leo", url="https://example.com")])
    hooks.reading("https://www.example.com/contents")
    hooks.contents({every[0].id: ["Ingredients", "Mixing"], every[1].id: ["Starter"]})


async def fake_merge(inputs, understanding, sources, on_partial=None) -> Outline:
    if on_partial:
        on_partial('{"plan": ["Basics", "Sourdough"], "title": "Bread baking", "description": "x", "parts": [')
    return PROPOSAL


async def fake_check(inputs, understanding, draft) -> outline.Changed:
    return outline.Changed(outline=draft, changes="No changes needed.")


@pytest.fixture
def client(tmp_path, monkeypatch) -> Iterator[TestClient]:
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    monkeypatch.setattr(settings, "token", "")

    async def write(book, topic) -> AsyncIterator[str]:
        for chunk in ["Gluten forms ", "when flour meets water."]:
            yield chunk

    async def reply(book, topic, quote, history) -> AsyncIterator[str]:
        yield f"You asked {len(history)} question(s) about “{quote}”."

    monkeypatch.setattr(research, "research", fake_research)
    monkeypatch.setattr(outline, "merge", fake_merge)
    monkeypatch.setattr(outline, "check", fake_check)
    monkeypatch.setattr(writer, "write", write)
    monkeypatch.setattr(tutor, "reply", reply)
    with TestClient(create_app()) as c:
        yield c


def events(client: TestClient, path: str) -> list[tuple[str, dict]]:
    with client.stream("GET", path) as response:
        assert response.status_code == 200
        body = "".join(response.iter_text())
    out = []
    for block in body.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        out.append((lines["event"], json.loads(lines["data"])))
    return out


def settled(client: TestClient, book_id: int, until=lambda b: b["build"]["state"] != "building") -> dict:
    for _ in range(200):
        book = client.get(f"/api/books/{book_id}").json()
        if until(book):
            return book
        time.sleep(0.02)
    raise AssertionError(f"build didn't settle: {book['build']}")


def new_draft(client: TestClient) -> dict:
    created = client.post("/api/books", json=INPUTS)
    assert created.status_code == 201, created.text
    return settled(client, created.json()["id"])


def new_book(client: TestClient) -> dict:
    draft = new_draft(client)
    book = client.post(f"/api/books/{draft['id']}/publish")
    assert book.status_code == 200, book.text
    return book.json()


# ---- building a book --------------------------------------------------------


def test_build_review_and_publish(client: TestClient) -> None:
    draft = new_draft(client)
    build = draft["build"]
    assert build["state"] == "ready"
    assert [(s["key"], s["state"]) for s in build["stages"]] == [
        ("understand", "done"), ("sources", "done"), ("contents", "done"), ("merge", "done"), ("check", "done"),
    ]
    assert build["understanding"] == "Making bread by hand, for a home baker."
    assert build["stages"][1]["label"] == "Found 2 sources"
    assert build["stages"][1]["detail"] == "1 reference book and 1 write-up."
    assert build["stages"][2]["detail"] == "3 chapter and section titles collected."
    assert [(s["origin"], s["contents_count"]) for s in draft["sources"]] == [("user", 2), ("found", 1)]
    assert draft["known"] == "I can follow a recipe."
    assert [len(p["topics"]) for p in draft["parts"]] == [2, 1]

    # Drafts aren't on the shelf yet, but the library lists them.
    library = client.get("/api/library").json()
    assert library["books"] == [] and library["drafts"][0]["build_state"] == "ready"

    edited = PROPOSAL.model_copy(deep=True)
    edited.parts[1].topics.append(OutlineTopic(title="Shaping", brief=""))
    book = client.put(f"/api/books/{draft['id']}/outline", json=edited.model_dump()).json()
    assert [t["number"] for p in book["parts"] for t in p["topics"]] == [1, 2, 3, 4]

    book = client.post(f"/api/books/{draft['id']}/publish").json()
    assert book["status"] == "active" and book["build"] is None

    # Topics are fixed once the book is added.
    assert client.put(f"/api/books/{draft['id']}/outline", json=edited.model_dump()).status_code == 409
    library = client.get("/api/library").json()
    assert library["totals"] == {"books": 1, "topics": 4, "threads": 0}
    assert library["drafts"] == []


def test_revise(client: TestClient, monkeypatch) -> None:
    draft = new_draft(client)

    async def revise(inputs, understanding, current, instruction) -> outline.Changed:
        assert instruction == "Make it shorter"
        shorter = Outline(title=current.title, description=current.description, parts=current.parts[:1])
        return outline.Changed(outline=shorter, changes="Dropped the sourdough part.")

    monkeypatch.setattr(outline, "revise", revise)
    revised = client.post(f"/api/books/{draft['id']}/revise", json={"instruction": "Make it shorter"}).json()
    assert revised["changes"] == "Dropped the sourdough part."
    assert [p["title"] for p in revised["book"]["parts"]] == ["Basics"]


def test_stop_then_draft_outline_again(client: TestClient, monkeypatch) -> None:
    async def slow_merge(inputs, understanding, sources, on_partial=None) -> Outline:
        await asyncio.sleep(30)
        return PROPOSAL

    monkeypatch.setattr(outline, "merge", slow_merge)
    created = client.post("/api/books", json=INPUTS).json()
    settled(client, created["id"], until=lambda b: b["build"]["stages"][3]["state"] == "run")

    stopped = client.delete(f"/api/books/{created['id']}/build").json()
    assert stopped["build"]["state"] == "stopped"
    assert stopped["parts"] == []
    assert client.post(f"/api/books/{created['id']}/publish").status_code == 409

    # The research is kept; only the outline is drafted again.
    monkeypatch.setattr(outline, "merge", fake_merge)
    monkeypatch.setattr(research, "research", None)  # would fail if called
    client.post(f"/api/books/{created['id']}/build", json={})
    book = settled(client, created["id"])
    assert book["build"]["state"] == "ready" and len(book["parts"]) == 2


def test_failed_build_reports_the_error(client: TestClient, monkeypatch) -> None:
    async def broken(inputs, understanding, sources, on_partial=None) -> Outline:
        raise ClaudeError("Your Claude Console organization is out of API credits.")

    monkeypatch.setattr(outline, "merge", broken)
    created = client.post("/api/books", json=INPUTS).json()
    book = settled(client, created["id"])
    assert book["build"]["state"] == "failed"
    assert book["build"]["error"] == "Your Claude Console organization is out of API credits."
    assert book["build"]["stages"][3]["state"] == "wait"


def test_no_research_without_search_or_sources(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(research, "research", None)  # would fail if called
    created = client.post("/api/books", json={**INPUTS, "search_web": False, "sources": []}).json()
    book = settled(client, created["id"])
    assert [(s["key"], s["state"]) for s in book["build"]["stages"]][:3] == [
        ("understand", "done"), ("sources", "skip"), ("contents", "skip"),
    ]
    assert book["build"]["state"] == "ready"


# ---- Claude plumbing --------------------------------------------------------


def test_partial_outline_holds_back_the_streaming_topic() -> None:
    text = (
        '{"plan": ["Basics", "Sourdough", "Baking"], "title": "Bread baking", "description": "From flour",'
        ' "parts": [{"title": "Basics", "topics": [{"title": "Flour", "brief": "Gluten."}, {"title": "Yeast", "brief": "Ti'
    )
    draft = outline.partial(text)
    assert draft is not None
    assert draft.title == "Bread baking" and draft.planned == 3
    assert [(p.title, [t.title for t in p.topics]) for p in draft.parts] == [("Basics", ["Flour"])]


class Block:
    def __init__(self, **fields: Any) -> None:
        self.fields = fields
        self.type = fields["type"]
        self.name = fields.get("name")
        self.input = fields.get("input")

    def to_dict(self) -> dict[str, Any]:
        return dict(self.fields)


class Reply:
    def __init__(self, stop_reason: str, *blocks: Block) -> None:
        self.stop_reason = stop_reason
        self.content = list(blocks)
        self.container = None


class Row:
    def __init__(self, i: int, title: str) -> None:
        self.id, self.title, self.kind, self.author, self.url = i, title, "book", "", ""


class RecordingHooks:
    """Research hooks that note each call; found sources are numbered after the reader's own."""

    def __init__(self, mine: list[Row]) -> None:
        self.mine = mine
        self.calls: list[tuple[str, Any]] = []

    def understood(self, summary: str) -> None: self.calls.append(("understood", summary))
    def searching(self, query: str) -> None: self.calls.append(("searching", query))
    def reading(self, url: str) -> None: self.calls.append(("reading", url))
    def contents(self, tocs: dict) -> None: self.calls.append(("contents", tocs))

    def found(self, sources: list[Found]) -> list:
        self.calls.append(("found", [s.title for s in sources]))
        return [*self.mine, Row(len(self.mine) + 1, sources[0].title)]


def test_research_loop_follows_the_tool_calls(monkeypatch) -> None:
    monkeypatch.setattr(settings, "api_key", "sk-ant-test")
    replies = iter([
        Reply("tool_use",
              Block(type="server_tool_use", id="s1", name="web_search", input={"query": "sourdough books"}),
              Block(type="web_search_tool_result", tool_use_id="s1", content=[]),
              Block(type="tool_use", id="t1", name="note_understanding", input={"summary": "Bread, for a home baker."})),
        Reply("pause_turn", Block(type="server_tool_use", id="s2", name="web_search", input={"query": "bread"})),
        Reply("tool_use", Block(type="tool_use", id="t2", name="record_sources", input={"sources": [
            {"kind": "book", "title": "Tartine Bread", "author": "Chad Robertson", "url": ""},
        ]})),
        Reply("end_turn", Block(type="text", text="Done.")),
        Reply("tool_use", Block(type="tool_use", id="t3", name="record_contents", input={"contents": [
            {"source": 2, "titles": ["Basic country bread", "Shaping"]},
            {"source": 9, "titles": ["Out of range"]},
        ]})),
    ])
    sent: list[list[dict]] = []

    async def fake_message(**kwargs: Any) -> Reply:
        sent.append([dict(m) for m in kwargs["messages"]])
        reply = next(replies)
        for block in reply.content:
            kwargs["on_block"](block)
        return reply

    monkeypatch.setattr(claude, "message", fake_message)

    hooks = RecordingHooks([Row(1, "Flour Water Salt Yeast")])
    inputs = BookInputs(area="Bread", sources=[{"kind": "book", "title": "Flour Water Salt Yeast"}])
    asyncio.run(research.research(inputs, hooks.mine, hooks))  # type: ignore[arg-type]

    assert hooks.calls == [
        ("searching", "sourdough books"),
        ("understood", "Bread, for a home baker."),
        ("searching", "bread"),
        ("found", ["Tartine Bread"]),
        ("contents", {2: ["Basic country bread", "Shaping"]}),
    ]
    assert "1. Flour Water Salt Yeast (book)" in sent[0][0]["content"]
    # Each client tool call gets a result; a paused turn is sent back as it was.
    assert sent[1][-1]["content"][0]["tool_use_id"] == "t1"
    assert sent[2][-1]["role"] == "assistant" and sent[2][-1]["content"][0]["id"] == "s2"
    assert "2. Tartine Bread" in sent[3][-1]["content"][0]["content"]
    assert sent[4][-1] == {"role": "user", "content": "Continue with the next step: call its tool."}


def test_echo_drops_the_declined_attempt_before_a_fallback() -> None:
    content = [
        Block(type="thinking", thinking="", signature="x"),
        Block(type="text", text="Partial"),
        Block(type="server_tool_use", id="a", name="web_search", input={}),
        Block(type="server_tool_use", id="b", name="web_search", input={}),
        Block(type="web_search_tool_result", tool_use_id="b", content=[]),
        Block(type="tool_use", id="c", name="note_understanding", input={}),
        Block(type="fallback"),
        Block(type="thinking", thinking="", signature="y"),
        Block(type="text", text="Rest"),
    ]
    kept = claude.echo(content)
    assert [(b["type"], b.get("id")) for b in kept] == [
        ("text", None), ("server_tool_use", "b"), ("web_search_tool_result", None),
        ("fallback", None), ("thinking", None), ("text", None),
    ]


def test_research_runs_in_steps_through_claude_code(monkeypatch) -> None:
    monkeypatch.setattr(settings, "api_key", "")
    answers = iter([
        {"summary": "Bread, for a home baker."},
        {"sources": [{"kind": "book", "title": "Tartine Bread", "author": "Chad Robertson", "url": ""}]},
        {"contents": [{"source": 2, "titles": ["Basic country bread"]}, {"source": 9, "titles": ["Out of range"]}]},
    ])
    asked: list[dict[str, Any]] = []

    async def fake_complete_json(**kwargs: Any) -> str:
        asked.append(kwargs)
        for tool in kwargs.get("tools", []):
            kwargs["on_tool"](tool, {"WebSearch": {"query": "sourdough books"}, "WebFetch": {"url": "https://example.com/toc"}}[tool])
        return json.dumps(next(answers))

    monkeypatch.setattr(claude_code, "complete_json", fake_complete_json)
    hooks = RecordingHooks([Row(1, "Flour Water Salt Yeast")])
    inputs = BookInputs(area="Bread", sources=[{"kind": "book", "title": "Flour Water Salt Yeast"}])
    asyncio.run(research.research(inputs, hooks.mine, hooks))  # type: ignore[arg-type]

    assert hooks.calls == [
        ("understood", "Bread, for a home baker."),
        ("searching", "sourdough books"),
        ("found", ["Tartine Bread"]),
        ("reading", "https://example.com/toc"),
        ("contents", {2: ["Basic country bread"]}),
    ]
    prompts = [a["messages"][0]["content"] for a in asked]
    assert [a.get("tools", []) for a in asked] == [[], ["WebSearch"], ["WebFetch"]]
    assert "My sources:\n1. Flour Water Salt Yeast (book)" in prompts[0]
    assert "The area, restated: Bread, for a home baker." in prompts[1]
    assert "Sources:\n1. Flour Water Salt Yeast (book)\n2. Tartine Bread (book)" in prompts[2]


# ---- Claude Code ------------------------------------------------------------

FAKE_CLAUDE = """\
import json, os, sys
args = sys.argv[1:]
with open(args[args.index("--system-prompt-file") + 1]) as f:
    system = f.read()
with open(os.environ["FAKE_CLAUDE_LOG"], "w") as log:
    json.dump({"args": args, "prompt": sys.stdin.read(), "system": system,
               "max_tokens": os.environ.get("CLAUDE_CODE_MAX_OUTPUT_TOKENS")}, log)
with open(os.environ["FAKE_CLAUDE_OUTPUT"]) as f:
    sys.stdout.write(f.read())
sys.exit(int(os.environ["FAKE_CLAUDE_EXIT"]))
"""


@pytest.fixture
def fake_claude(tmp_path, monkeypatch) -> Callable[..., Callable[[], dict[str, Any]]]:
    """A stand-in `claude` that prints the given stream-json messages; returns how it was called."""
    script = tmp_path / "bin" / "claude"
    script.parent.mkdir()
    script.write_text(f"#!{sys.executable}\n{FAKE_CLAUDE}")
    script.chmod(0o755)
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    monkeypatch.setattr(settings, "api_key", "")
    monkeypatch.setattr(settings, "claude_path", str(script))
    monkeypatch.setenv("FAKE_CLAUDE_LOG", str(tmp_path / "call.json"))
    monkeypatch.setenv("FAKE_CLAUDE_OUTPUT", str(tmp_path / "output.jsonl"))

    def respond(*messages: dict[str, Any], exit_code: int = 0) -> Callable[[], dict[str, Any]]:
        (tmp_path / "output.jsonl").write_text("".join(json.dumps(m) + "\n" for m in messages))
        monkeypatch.setenv("FAKE_CLAUDE_EXIT", str(exit_code))
        return lambda: json.loads((tmp_path / "call.json").read_text())

    return respond


def _event(event: dict[str, Any]) -> dict[str, Any]:
    return {"type": "stream_event", "parent_tool_use_id": None, "event": event}


def _result(**fields: Any) -> dict[str, Any]:
    return {"type": "result", "subtype": "success", "is_error": False, "result": "", **fields}


def _arg(args: list[str], flag: str) -> str:
    return args[args.index(flag) + 1]


def test_claude_code_streams_a_reply(fake_claude) -> None:
    call = fake_claude(
        {"type": "system", "subtype": "init"},
        _event({"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}}),
        _event({"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "Kneading "}}),
        _event({"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "builds gluten."}}),
        {"type": "assistant", "parent_tool_use_id": None, "message": {"content": [{"type": "text", "text": "Kneading builds gluten."}]}},
        _result(result="Kneading builds gluten."),
    )
    system = [{"type": "text", "text": "Be brief."}, {"type": "text", "text": "The book.", "cache_control": {"type": "ephemeral"}}]
    history = [
        {"role": "user", "content": "What is gluten?"},
        {"role": "assistant", "content": "A protein network."},
        {"role": "user", "content": "Why knead?"},
    ]

    async def reply() -> list[str]:
        return [t async for t in claude.stream_text(system=system, messages=history, effort="low", max_tokens=16000)]

    assert asyncio.run(reply()) == ["Kneading ", "builds gluten."]
    sent = call()
    assert sent["system"] == "Be brief.\n\nThe book."
    assert "<user>\nWhat is gluten?\n</user>\n<assistant>\nA protein network.\n</assistant>" in sent["prompt"]
    assert sent["prompt"].endswith("Reply to the user's new message:\nWhy knead?")
    args = sent["args"]
    assert _arg(args, "--model") == settings.model and _arg(args, "--effort") == "low"
    assert _arg(args, "--tools") == "" and "--allowedTools" not in args and "--json-schema" not in args
    assert {"-p", "--safe-mode", "--no-session-persistence"} <= set(args)
    assert sent["max_tokens"] == "16000"
    assert list((settings.data_dir / "claude").iterdir()) == []  # the system prompt file is gone


def test_claude_code_returns_structured_output(fake_claude) -> None:
    def structured(partial: str) -> dict[str, Any]:
        return _event({"type": "content_block_delta", "index": 1, "delta": {"type": "input_json_delta", "partial_json": partial}})

    call = fake_claude(
        {"type": "assistant", "parent_tool_use_id": None, "message": {"content": [
            {"type": "tool_use", "name": "WebSearch", "input": {"query": "bread books"}}]}},
        {"type": "assistant", "parent_tool_use_id": "toolu_1", "message": {"content": [
            {"type": "tool_use", "name": "WebFetch", "input": {"url": "https://inside.a.subagent"}}]}},
        _event({"type": "content_block_start", "index": 1, "content_block": {"type": "tool_use", "name": "StructuredOutput"}}),
        structured('{"title": "Br'),
        _event({"type": "content_block_start", "index": 1, "content_block": {"type": "tool_use", "name": "StructuredOutput"}}),
        structured('{"title": "Bre'),
        structured('ad"}'),
        {"type": "assistant", "parent_tool_use_id": None, "message": {"content": [
            {"type": "tool_use", "name": "StructuredOutput", "input": {"title": "Bread"}}]}},
        _result(structured_output={"title": "Bread"}),
    )
    partials: list[str] = []
    tools: list[tuple[str, dict]] = []
    text = asyncio.run(claude_code.complete_json(
        system="Outline books.",
        messages=[{"role": "user", "content": "Outline bread."}],
        schema={"type": "object"},
        effort="medium",
        max_tokens=32000,
        on_text=partials.append,
        tools=["WebSearch"],
        on_tool=lambda name, args: tools.append((name, args)),
    ))
    assert json.loads(text) == {"title": "Bread"}
    assert partials == ['{"title": "Br', '{"title": "Bre', '{"title": "Bread"}']  # a retried answer starts over
    assert tools == [("WebSearch", {"query": "bread books"})]
    sent = call()
    assert sent["prompt"] == "Outline bread."
    assert _arg(sent["args"], "--tools") == "WebSearch" == _arg(sent["args"], "--allowedTools")
    assert json.loads(_arg(sent["args"], "--json-schema")) == {"type": "object"}

    fake_claude(_result(result="Here you go."))
    with pytest.raises(ClaudeError, match="without the expected structure"):
        asyncio.run(claude.complete_json(system="s", messages=[{"role": "user", "content": "x"}], schema={}, effort="low", max_tokens=10))


def test_claude_code_failures_say_what_to_do(fake_claude, tmp_path, monkeypatch) -> None:
    async def reply() -> str:
        return "".join([t async for t in claude.stream_text(
            system="s", messages=[{"role": "user", "content": "Hi"}], effort="low", max_tokens=10
        )])

    fake_claude(_result(is_error=True, api_error="no_credential", result="Not logged in · Please run /login"), exit_code=1)
    with pytest.raises(ClaudeError, match="Run `claude` in a terminal, sign in"):
        asyncio.run(reply())

    fake_claude(_result(is_error=True, result="You've hit your limit · resets 3pm"), exit_code=1)
    with pytest.raises(ClaudeError, match="^Claude Code: You've hit your limit · resets 3pm$"):
        asyncio.run(reply())

    fake_claude(_result(stop_reason="refusal"))
    with pytest.raises(ClaudeError, match="declined"):
        asyncio.run(reply())

    fake_claude(exit_code=3)
    with pytest.raises(ClaudeError, match=r"stopped without answering \(exit code 3\)"):
        asyncio.run(reply())

    monkeypatch.setattr(settings, "claude_path", str(tmp_path / "nowhere" / "claude"))
    with pytest.raises(ClaudeError, match="isn't installed"):
        asyncio.run(reply())


# ---- reading ----------------------------------------------------------------


def test_page_is_written_on_first_open(client: TestClient) -> None:
    draft = new_draft(client)
    first = draft["parts"][0]["topics"][0]
    assert client.post(f"/api/topics/{first['id']}/write").status_code == 409  # still a draft
    client.post(f"/api/books/{draft['id']}/publish")

    topic = client.get(f"/api/topics/{first['id']}").json()
    assert topic["content"] is None and topic["next"]["number"] == 2

    assert client.post(f"/api/topics/{first['id']}/write").status_code == 202
    stream = events(client, f"/api/topics/{first['id']}/stream")
    assert "".join(e[1]["text"] for e in stream if e[0] == "delta") == "Gluten forms when flour meets water."
    assert stream[-1] == ("done", {"topic_id": first["id"]})

    topic = client.get(f"/api/topics/{first['id']}").json()
    assert topic["content"] == "Gluten forms when flour meets water."
    assert topic["reading_minutes"] == 1
    assert client.post(f"/api/topics/{first['id']}/write").status_code == 409

    client.post(f"/api/topics/{first['id']}/visit")
    client.put(f"/api/topics/{first['id']}/read", json={"read": True})
    library = client.get("/api/library").json()
    assert library["continue_reading"]["topic"]["id"] == first["id"]
    assert library["books"][0]["read_count"] == 1


def test_writing_can_be_stopped(client: TestClient, monkeypatch) -> None:
    book = new_book(client)
    topic_id = book["parts"][0]["topics"][0]["id"]

    async def slow(book, topic) -> AsyncIterator[str]:
        yield "Gluten "
        await asyncio.sleep(30)
        yield "never"

    monkeypatch.setattr(writer, "write", slow)
    client.post(f"/api/topics/{topic_id}/write")
    for _ in range(100):
        if client.get(f"/api/topics/{topic_id}").json()["writing"]:
            break
        time.sleep(0.02)
    assert client.delete(f"/api/topics/{topic_id}/write").status_code == 204
    assert events(client, f"/api/topics/{topic_id}/stream")[-1] == ("error", {"message": "Stopped."})
    assert client.get(f"/api/topics/{topic_id}").json()["content"] is None


def test_thread_conversation(client: TestClient) -> None:
    book = new_book(client)
    topic_id = book["parts"][0]["topics"][0]["id"]

    thread = client.post(
        f"/api/topics/{topic_id}/threads",
        json={"quote": "gluten forms", "content": "Why does kneading matter?"},
    ).json()
    assert thread["title"] == "Why does kneading matter?"
    stream = events(client, f"/api/threads/{thread['id']}/stream")
    assert stream[-1][0] == "done"
    assert stream[-1][1]["message"]["content"] == "You asked 1 question(s) about “gluten forms”."

    client.post(f"/api/threads/{thread['id']}/messages", json={"content": "And resting?"})
    events(client, f"/api/threads/{thread['id']}/stream")
    detail = client.get(f"/api/threads/{thread['id']}").json()
    assert [m["role"] for m in detail["messages"]] == ["user", "assistant", "user", "assistant"]
    assert detail["pending"] is False

    topic = client.get(f"/api/topics/{topic_id}").json()
    assert [t["id"] for t in topic["threads"]] == [thread["id"]]
    assert client.get("/api/library").json()["recent_threads"][0]["message_count"] == 4


def test_failed_reply_can_be_retried(client: TestClient, monkeypatch) -> None:
    book = new_book(client)
    topic_id = book["parts"][0]["topics"][0]["id"]

    async def broken(book, topic, quote, history) -> AsyncIterator[str]:
        raise ClaudeError("Claude is rate-limited right now. Try again in a minute.")
        yield ""  # pragma: no cover

    monkeypatch.setattr(tutor, "reply", broken)
    thread = client.post(f"/api/topics/{topic_id}/threads", json={"content": "Hello?"}).json()
    assert events(client, f"/api/threads/{thread['id']}/stream")[-1] == (
        "error", {"message": "Claude is rate-limited right now. Try again in a minute."}
    )

    monkeypatch.setattr(tutor, "reply", lambda *a: _one("Hi."))
    client.post(f"/api/threads/{thread['id']}/respond")
    assert events(client, f"/api/threads/{thread['id']}/stream")[-1][0] == "done"
    assert client.get(f"/api/threads/{thread['id']}").json()["messages"][-1]["content"] == "Hi."


async def _one(text: str) -> AsyncIterator[str]:
    yield text


def test_search(client: TestClient) -> None:
    new_book(client)
    results = client.get("/api/search", params={"q": "ferment"}).json()
    assert [hit["title"] for hit in results["topics"]] == ["Fermentation"]
    assert client.get("/api/search", params={"q": "100%"}).json()["topics"] == []


def test_token_is_required_when_set(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(settings, "token", "s3cret")
    assert client.get("/api/library").status_code == 401
    assert client.get("/api/library", headers={"Authorization": "Bearer s3cret"}).status_code == 200


def test_new_answers_keep_a_files_text(client: TestClient) -> None:
    notes = {"kind": "notes", "title": "my-notes.md", "text": "Hydration is the ratio of water to flour."}
    created = client.post("/api/books", json={**INPUTS, "search_web": False, "sources": [notes]}).json()
    settled(client, created["id"])
    resent = {**INPUTS, "search_web": False, "goal": "Bake rye", "sources": [{"kind": "notes", "title": "my-notes.md"}]}
    client.post(f"/api/books/{created['id']}/build", json={"inputs": resent})
    settled(client, created["id"])
    from carrel.books import store
    assert [s.text for s in store.sources(created["id"])] == [notes["text"]]


# ---- importing a folder -----------------------------------------------------


def test_import_a_folder_of_markdown(client: TestClient, tmp_path) -> None:
    from carrel.importer import import_folder

    folder = tmp_path / "field-notes"
    files = {
        "README.md": "# Field notes\n\n*Notes on things.*\n\n1. [First](2-basics/01-first.md)\n",
        "00-glossary.md": "# Glossary\n\nTerms used throughout.\n",
        "2-basics/01-first.md": (
            "# Chapter 1 — First\n\n*What comes first?*\n\n"
            "State $s_t$ costs \\$5, not $5 or $10; see [next](02-second.md) or [docs](https://example.com).\n\n"
            "```sh\necho $HOME\n```\n\n$$\nx = $y$\n$$\n"
        ),
        "2-basics/02-second.md": "# Second\n",
        "2-basics/picture.png": "not markdown",
        "10-advanced/notes/deep-dive.md": "Deep text.\n",
        ".drafts/secret.md": "# Hidden\n\nSkipped.\n",
    }
    for name, text in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(text)
    (folder / "empty").mkdir()

    imported = import_folder(folder)
    assert (imported.parts, imported.topics, imported.written) == (3, 5, 4)

    book = client.get(f"/api/books/{imported.book_id}").json()
    assert (book["status"], book["title"], book["description"]) == ("active", "Field notes", "Notes on things.")
    outline = [(p["title"], [(t["number"], t["title"], t["written"]) for t in p["topics"]]) for p in book["parts"]]
    assert outline == [
        ("Introduction", [(1, "About this book", True), (2, "Glossary", True)]),
        ("Basics", [(3, "Chapter 1 — First", True), (4, "Second", False)]),
        ("Advanced", [(5, "Deep dive", True)]),
    ]
    first, second = book["parts"][1]["topics"]
    assert first["brief"] == "What comes first?"

    page = client.get(f"/api/topics/{first['id']}").json()["content"]
    assert page.startswith("*What comes first?*")  # the heading is shown as the title, not in the page
    assert "State $$s_t$$ costs \\$5, not $5 or $10; see next or [docs](https://example.com)." in page
    assert "echo $HOME" in page and "x = $y$" in page  # code and display math are left alone
    readme = client.get(f"/api/topics/{book['parts'][0]['topics'][0]['id']}").json()["content"]
    assert readme == "*Notes on things.*\n\n1. First"

    # A file with nothing under its heading is written by Claude when opened.
    assert client.post(f"/api/topics/{second['id']}/write").status_code == 202

    with pytest.raises(ValueError, match="No Markdown files"):
        import_folder(folder / "empty")
