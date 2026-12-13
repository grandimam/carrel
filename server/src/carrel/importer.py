"""Add a folder of Markdown files to the library as a finished book.

The folder becomes the book, each subfolder a part and each Markdown file a
topic whose page is the file's text. Files at the top of the folder come first,
in a part of their own; a README there names the book and becomes its opening
page. Folders and files are taken in name order, with numbers compared as
numbers, so ``2-…`` comes before ``10-…``.

A file's ``# heading`` becomes its topic's title (the page shows the title
above it), and its first paragraph the topic's brief. Pages keep their text,
with two changes so they read the same in Carrel:

- Links to other files keep only their text, since the files aren't there.
- Inline math written ``$x$`` is stored as ``$$x$$``. The app renders only
  double dollars as math, so prices on pages Claude writes aren't taken for it.

A file with nothing under its heading is left unwritten, for Claude to write
when it's opened.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .app import SCHEMAS
from .books import store as books
from .books.schemas import BookInputs, OutlinePart, OutlineTopic
from .core import db
from .topics import store as topics

EXTENSIONS = {".md", ".markdown"}
INTRO_PART = "Introduction"
README_TOPIC = "About this book"


@dataclass
class Page:
    title: str
    brief: str
    content: str  # empty when there's nothing under the heading


@dataclass
class Imported:
    book_id: int
    title: str
    parts: int
    topics: int
    written: int


# ---- reading a file ---------------------------------------------------------

_HEADING = re.compile(r"^#\s+(.+?)(?:\s+#+)?\s*$")
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
_DISPLAY_MATH = re.compile(r"^\s*\$\$\s*$")
# Left to right on one line: a code span, an escaped character and a double
# dollar are kept as they are; inline math and links to local files are changed.
# Inline math follows Pandoc: no space just inside the dollars, and no digit
# right after the closing one, so "$5 and $10" stays text. A space before the
# closing dollar is allowed when there's a LaTeX command inside, as in "$x = $".
_INLINE = re.compile(
    r"(?P<code>(?P<ticks>`+).+?(?<!`)(?P=ticks)(?!`))"
    r"|\\."
    r"|\$\$"
    r"|\$(?![\s$])(?P<math>(?:\\.|[^\\$])+?(?<!\s)|(?:\\.|[^\\$])*?\\.(?:\\.|[^\\$])*?)\$(?!\d)"
    r"|!?\[(?P<label>[^\]]*)\]\((?![a-zA-Z][a-zA-Z0-9+.-]*:|#)[^)]*\)"
)


def _inline(line: str) -> str:
    def change(m: re.Match[str]) -> str:
        if m["math"] is not None:
            return f"$${m['math']}$$"
        if m["label"] is not None:
            return _inline(m["label"])
        return m[0]

    return _INLINE.sub(change, line)


def convert(text: str) -> str:
    """A file's Markdown as Carrel stores a page: local links unlinked, inline math in double dollars."""
    out: list[str] = []
    fence: str | None = None
    in_math = False
    for line in text.splitlines():
        if fence:
            if line.strip().startswith(fence):
                fence = None
        elif in_math:
            in_math = not _DISPLAY_MATH.match(line)
        elif m := _FENCE.match(line):
            fence = m[1][0] * 3
        elif _DISPLAY_MATH.match(line):
            in_math = True
        else:
            line = _inline(line)
        out.append(line)
    return "\n".join(out).strip()


def _plain(paragraph: str) -> str:
    """A paragraph as one line of text, for a brief or a description."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", paragraph)
    text = " ".join(text.split())
    for mark in ("**", "*", "__", "_"):
        if len(text) > 2 * len(mark) and text.startswith(mark) and text.endswith(mark):
            text = text[len(mark) : -len(mark)]
            break
    return text


def _first_paragraph(body: str) -> str:
    for block in re.split(r"\n\s*\n", body):
        block = block.strip()
        if block and not re.match(r"(#|\||`{3}|~{3}|\$\$|>|[-*+]\s|\d+[.)]\s|<)", block):
            return _plain(block)
    return ""


def _shorten(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[: limit - 1].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def humanize(name: str) -> str:
    """A file or folder name as a title: ``03-the-agent-loop`` → ``The agent loop``."""
    words = re.sub(r"[-_\s]+", " ", re.sub(r"^\d+[-_.\s]+", "", name)).strip() or name
    return words[0].upper() + words[1:]


def _read(path: Path) -> tuple[str | None, str]:
    """A file's ``# heading``, if it opens with one, and the text below it."""
    lines = path.read_text(encoding="utf-8").replace("\r\n", "\n").lstrip("\ufeff").split("\n")
    first = next((i for i, line in enumerate(lines) if line.strip()), 0)
    if lines and (heading := _HEADING.match(lines[first])):
        return heading[1].strip(), "\n".join(lines[first + 1 :])
    return None, "\n".join(lines)


def read_page(path: Path) -> Page:
    heading, body = _read(path)
    return Page(
        title=_shorten(heading or humanize(path.stem), 200),
        brief=_shorten(_first_paragraph(body), 600),
        content=convert(body),
    )


# ---- reading a folder -------------------------------------------------------


def _order(path: Path) -> list[object]:
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", path.name)]


def _visible(path: Path) -> bool:
    return not path.name.startswith((".", "_"))


def _markdown(folder: Path) -> list[Path]:
    """The Markdown files in a folder and the folders inside it, in reading order."""
    found: list[Path] = []
    for entry in sorted(filter(_visible, folder.iterdir()), key=_order):
        if entry.is_dir():
            found.extend(_markdown(entry))
        elif entry.suffix.lower() in EXTENSIONS:
            found.append(entry)
    return found


def read_folder(folder: Path) -> tuple[str, str, list[tuple[str, list[Page]]]]:
    """The book's title, description and parts, each a title and its pages."""
    entries = sorted(filter(_visible, folder.iterdir()), key=_order)
    readme = next((e for e in entries if e.is_file() and e.name.lower() in {"readme.md", "readme.markdown"}), None)
    top = [e for e in entries if e.is_file() and e.suffix.lower() in EXTENSIONS and e != readme]
    folders = [(e, _markdown(e)) for e in entries if e.is_dir()]
    folders = [(f, files) for f, files in folders if files]

    title, description, intro = humanize(folder.name), "", []
    if readme:
        heading, body = _read(readme)
        title = heading or title
        description = _first_paragraph(body)
        intro.append(Page(README_TOPIC, _shorten(description, 600), convert(body)))
    intro.extend(read_page(p) for p in top)

    parts: list[tuple[str, list[Page]]] = []
    if intro:
        parts.append((INTRO_PART if folders else title, intro))
    for sub, files in folders:
        parts.append((_shorten(humanize(sub.name), 200), [read_page(p) for p in files]))
    if not parts:
        raise ValueError(f"No Markdown files in {folder}.")
    return _shorten(title, 200), _shorten(description, 600), parts


# ---- adding the book --------------------------------------------------------


def import_folder(folder: Path) -> Imported:
    folder = folder.expanduser().resolve()
    if not folder.is_dir():
        raise ValueError(f"{folder} isn't a folder.")
    title, description, parts = read_folder(folder)
    outline = [
        OutlinePart(title=name, topics=[OutlineTopic(title=p.title, brief=p.brief) for p in pages])
        for name, pages in parts
    ]
    pages = [page for _, part in parts for page in part]

    db.init(SCHEMAS)
    book_id = books.create_draft(BookInputs(area=title if len(title) >= 2 else folder.name, search_web=False))
    books.replace_outline(book_id, title, description, outline)
    book = books.get(book_id)
    assert book is not None
    numbered = [t for part in book.parts for t in part.topics]
    written = 0
    for topic, page in zip(numbered, pages, strict=True):
        if page.content:
            topics.save_page(topic.id, page.content)
            written += 1
    books.publish(book_id)  # last, so a failed import is left as a draft to delete
    return Imported(book_id, title, len(outline), len(pages), written)
