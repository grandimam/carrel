"""Sample content from the design, so a fresh install has something to open.

Adds "Agent platforms" with its 20 topics, the page for topic 07, topics 01–06
marked read, and one thread. Every other page is written by Claude when opened.
"""

from __future__ import annotations

from .app import SCHEMAS
from .books import store as books
from .books.schemas import BookInputs, Outline, OutlinePart, OutlineTopic, SourceIn
from .core import db
from .threads import store as threads
from .topics import store as topics

OUTLINE = Outline(
    title="Agent platforms",
    description="How to build a platform that runs AI agents on their own, from the agent loop down to the sandbox.",
    parts=[
        OutlinePart(title="Agent layer", topics=[
            OutlineTopic(title="The agent loop", brief="How a model, tools and a loop make an agent."),
            OutlineTopic(title="Tools and MCP", brief="Giving an agent actions, and the protocol that standardises them."),
            OutlineTopic(title="Context and memory", brief="What the agent sees each turn and what it keeps between runs."),
            OutlineTopic(title="Planning", brief="Breaking a goal into steps and revising the plan as results come in."),
            OutlineTopic(title="Multi-agent coordination", brief="When to split work across agents and how they hand off."),
        ]),
        OutlinePart(title="Runtime layer", topics=[
            OutlineTopic(title="Why agents need a runtime", brief="Long runs, crashes and waiting turn an agent into a distributed system."),
            OutlineTopic(title="Durable execution", brief="Checkpointing each step so a restarted run replays instead of redoing work."),
            OutlineTopic(title="Human approval", brief="Pausing a run for a person's decision without holding anything in memory."),
            OutlineTopic(title="Multi-tenancy", brief="Running many customers' agents on shared infrastructure safely."),
            OutlineTopic(title="Scheduling and queues", brief="Starting, prioritising and rate-limiting runs."),
            OutlineTopic(title="Observability", brief="Seeing what a run did and why."),
        ]),
        OutlinePart(title="Sandbox layer", topics=[
            OutlineTopic(title="Code isolation", brief="Running untrusted, model-written code without risking the host."),
            OutlineTopic(title="Filesystem and network scope", brief="Limiting what a sandbox can read, write and reach."),
            OutlineTopic(title="Credentials and identity", brief="Letting an agent act for a user without handing it secrets."),
            OutlineTopic(title="Snapshots and reuse", brief="Starting sandboxes fast by restoring prepared state."),
            OutlineTopic(title="Resource limits", brief="Capping CPU, memory, time and spend per run."),
        ]),
        OutlinePart(title="Operating it", topics=[
            OutlineTopic(title="Evals", brief="Measuring whether agents do the job before and after changes."),
            OutlineTopic(title="Tracing", brief="Following one run across model calls, tools and services."),
            OutlineTopic(title="Guardrails and prompt injection", brief="Keeping agents on task when inputs try to redirect them."),
            OutlineTopic(title="Cost control", brief="Where agent spend comes from and how to bound it."),
        ]),
    ],
)

INPUTS = BookInputs(
    area="Platforms for autonomous AI agents",
    goal="Build one myself",
    known="Python and web backends. New to agents.",
    depth="standard",
    sources=[
        SourceIn(kind="book", title="AI Engineering"),
        SourceIn(kind="book", title="Designing Data-Intensive Applications"),
        SourceIn(kind="write-up", title="The runtime behind production deep agents"),
    ],
)

DURABLE_EXECUTION = """\
An agent run can last hours. It waits on tools, on other services, and on people. If the process dies halfway through, you don't want to start again from the first step, because the earlier steps cost money and some of them already changed the outside world.

A durable runtime checkpoints each step: it saves the result as soon as the step finishes, so a restarted process replays the saved results instead of redoing the work. The agent's code looks like an ordinary loop, and the runtime keeps a log underneath it.

| Step | Call | Saved result | On restart |
| --- | --- | --- | --- |
| 01 | `search_docs` | 3 documents | Replayed |
| 02 | `draft_email` | 412 tokens | Replayed |
| 03 | `send_email` | Nothing saved | Runs again |
| 04 | `update_ticket` | Not reached | Not started |

Restarted after a crash at step 03: steps 01 and 02 come back from the log. Only step 03 runs again, and step 04 has not started.

## Waiting on people

Human approval works the same way. The run is saved, the process can exit, and nothing is held in memory while you decide. When the approval arrives, the runtime loads the log and the run continues from the step after the pause.

## Why platforms build this first

Memory, scheduling and multi-agent coordination all assume that a run can stop and resume without losing its place. Durable execution is the layer that makes that assumption true.
"""

THREAD_QUOTE = "replays the saved results instead of redoing the work"
THREAD = [
    ("user", "Why not just retry the whole run?"),
    ("assistant", "Steps cost money and have side effects. A full rerun calls the model again, which may give a different answer, and repeats actions such as sending an email. Replaying saved results avoids both."),
    ("user", "What if it crashes after sending the email but before saving?"),
    ("assistant", "Then the step runs again on restart and the email could go twice. So each side-effecting step carries an idempotency key, built from the run ID and the step's position, and the receiver ignores a key it has already seen.\n\n```python\n# the same key on every attempt\nkey = hash(run_id, step_index)\nsend_email(to, body, idempotency_key=key)\n```"),
]


def seed() -> int:
    db.init(SCHEMAS)
    book_id = books.create_draft(INPUTS)
    books.replace_outline(book_id, OUTLINE.title, OUTLINE.description, OUTLINE.parts)
    books.publish(book_id)
    book = books.get(book_id)
    assert book is not None
    by_number = {t.number: t for part in book.parts for t in part.topics}

    for number in range(1, 7):
        topics.set_read(by_number[number].id, True)
    page = by_number[7]
    topics.save_page(page.id, DURABLE_EXECUTION)
    books.mark_opened(book_id, page.id)

    (_, first), *rest = THREAD
    thread_id = threads.create(page.id, THREAD_QUOTE, first)
    for role, content in rest:
        threads.add_message(thread_id, role, content)
    return book_id
