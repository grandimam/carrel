<div align="center">

<img src="app/resources/icon.svg" alt="Carrel" width="128" height="128">

# Carrel

**Name anything you want to learn. Get a book about it, written for you,<br>with a tutor in the margin.**

[![Download for macOS](https://img.shields.io/badge/Download-macOS%20%C2%B7%20Apple%20silicon-1F45D6?logo=apple&logoColor=white)](https://github.com/grandimam/carrel/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-17181A)](LICENSE)
![Electron](https://img.shields.io/badge/Electron-45-17181A?logo=electron&logoColor=white)
![React](https://img.shields.io/badge/React-19-17181A?logo=react&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.13-17181A?logo=python&logoColor=white)
![Claude](https://img.shields.io/badge/Claude-Opus%205.5-1F45D6?logo=claude&logoColor=white)

[Quick start](#quick-start) · [How it works](#how-it-works) · [Configuration](#configuration) · [Development](#development)

<br>

<img src="docs/images/page.png" alt="A topic's page in Carrel, with a passage selected and the Start thread popover open" width="900">

</div>

<br>

A chat answers a question and moves on. Carrel gives you something you can come back to: a book with
a fixed table of contents, built from real reference material, where every page stays put and every
question you ask stays attached to the passage that raised it.

### A book, proposed from real sources

Describe the area, what you want to be able to do, what you already know, and how deep to go. Carrel
searches the web for reference books and engineering write-ups, reads their tables of contents, and
merges them into parts and topics ordered for your goal. You can watch it build, then review the
proposal: ask for changes in plain words or edit topics by hand. Nothing is added until you approve.

### Pages written once

Each topic's page is written the first time you open it, streamed as it's written, and then stays
fixed. Rereading costs nothing, and the page you discussed yesterday is the page you read today.

### Threads in the margin

Select any passage and start a thread with a tutor that has the page and the passage in front of it.
Threads stay attached to their passage, which is highlighted on the page, so you can find any
conversation where it started.

<table>
  <tr>
    <td width="50%"><img src="docs/images/library.png" alt="The library, with a book in progress and a draft being built"></td>
    <td width="50%"><img src="docs/images/thread.png" alt="A thread with the tutor, started from a passage on the page"></td>
  </tr>
  <tr>
    <td align="center"><sub><b>Library.</b> Pick up where you left off; drafts build in the background.</sub></td>
    <td align="center"><sub><b>Thread.</b> A conversation about one passage, beside the page.</sub></td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/images/build.png" alt="A new book being built: sources found, contents read, parts being merged"></td>
    <td width="50%"><img src="docs/images/review.png" alt="Reviewing a proposed book before adding it to the library"></td>
  </tr>
  <tr>
    <td align="center"><sub><b>Build.</b> Sources found, tables of contents read, parts drafted live.</sub></td>
    <td align="center"><sub><b>Review.</b> Ask for a change or edit topics, then add it.</sub></td>
  </tr>
</table>

## Quick start

### Install the app

Download **Carrel-0.3.1-arm64.dmg** from the [latest release](https://github.com/grandimam/carrel/releases/latest)
(Macs with Apple silicon), open it and drag Carrel to Applications.

Carrel isn't notarized by Apple yet, so macOS stops it the first time. Open Carrel once,
then go to **System Settings → Privacy & Security** and choose **Open Anyway**. Or, in Terminal:

```sh
xattr -dr com.apple.quarantine /Applications/Carrel.app
```

### Or run from source

You need [Node.js](https://nodejs.org) 22 or later and [uv](https://docs.astral.sh/uv/) (it installs
Python 3.13 for you).

```sh
git clone https://github.com/grandimam/carrel.git
cd carrel/app
npm install
npm run dev
```

The first launch downloads Electron and installs the server's dependencies, so it takes a moment.
After that, Carrel starts in a couple of seconds.

### Connect Claude

Carrel reaches Claude through [Claude Code](https://claude.com/claude-code), running `claude -p` on
the account you sign in to it with. Install it and sign in once:

```sh
curl -fsSL https://claude.ai/install.sh | bash   # or: brew install --cask claude-code
claude                                            # sign in, then quit
```

Carrel looks for `claude` on your `PATH` and where the installers put it (`~/.local/bin`,
`/opt/homebrew/bin`, `/usr/local/bin`). If yours is somewhere else, set `CARREL_CLAUDE` to its path.

To use an API key instead, set `ANTHROPIC_API_KEY` in your shell and start Carrel from source (the
installed app, opened from Finder, doesn't see shell variables). With a key set, Carrel calls the
Claude API directly and doesn't use Claude Code.

### Try the sample book

A finished sample book, *Agent platforms*, needs no Claude access to read. Add it with:

```sh
# The installed app
/Applications/Carrel.app/Contents/Resources/server/carrel-server --data-dir "$HOME/Library/Application Support/Carrel" seed

# From source
cd server && uv run carrel --data-dir "$HOME/Library/Application Support/Carrel" seed
```

### Add your own Markdown

A folder of Markdown files can become a book: each subfolder is a part and each file a topic, with
the file's text as its page. A README at the top names the book and becomes its first page. You can
start threads on these pages like any other.

```sh
# The installed app
/Applications/Carrel.app/Contents/Resources/server/carrel-server --data-dir "$HOME/Library/Application Support/Carrel" import ~/notes/my-book

# From source
cd server && uv run carrel --data-dir "$HOME/Library/Application Support/Carrel" import ~/notes/my-book
```

Files are taken in name order, with numbers compared as numbers (`2-…` before `10-…`). A file's
`# heading` becomes its title and its first paragraph the topic's summary. A file with nothing under
its heading is left for Claude to write when you open it. Links to other files keep only their text,
and math written as `$…$` or `$$…$$` is shown as math.

Carrel keeps its data in `~/Library/Application Support/Carrel` on macOS, `~/.config/Carrel` on
Linux and `%APPDATA%\Carrel` on Windows.

## How it works

Carrel is two programs. The **server** does all the work: storage, search and every Claude call. The
**app** is a thin Electron layer that starts the server, then draws what it returns.

```mermaid
flowchart LR
  subgraph app["app/ · Electron"]
    main["Main process"]
    ui["Window<br/>React · Tailwind · shadcn/ui"]
  end
  subgraph server["server/ · Python"]
    api["FastAPI<br/>books · topics · threads<br/>library · search"]
    db[("SQLite")]
  end
  claude["Claude<br/>through Claude Code,<br/>or the API with a key"]
  main -- "starts it on a free port,<br/>with a random token" --> api
  ui -- "HTTP and live streams,<br/>with that token" --> api
  api --> db
  api --> claude
```

| Task | Where | How Claude is used |
|---|---|---|
| Researching a book | `server/src/carrel/books/research.py` | Web search and web fetch, each step recorded as it finishes; medium effort |
| Drafting, checking and revising the outline | `books/outline.py` | Structured JSON output, shown part by part as it arrives; medium effort |
| Writing a page | `topics/writer.py` | Streamed into the page as it's written; medium effort |
| Tutor replies | `threads/tutor.py` | Streamed, with the conversation cached between turns; low effort |

Every request goes through `server/src/carrel/core/claude.py`. Without a key it runs `claude -p`
(`core/claude_code.py`) with Carrel's own system prompt, your Claude Code customizations turned off
and nothing added to your session history. With a key it calls the API and retries a declined request
on Anthropic's recommended fallback model. Either way, errors become messages you can act on.

**What uses Claude.** Proposing a book runs web searches and fetches and drafts the outline. Each page
is written once. Each thread reply is one request. Reading pages that are already written uses
nothing. Through Claude Code this counts toward your account's usage limits; with a key it's billed
to the key's organization.

## Configuration

| Variable | What it does |
|---|---|
| `CARREL_MODEL` | The Claude model for every task (default `claude-opus-5-5`) |
| `CARREL_CLAUDE` | Path to Claude Code's `claude`, if Carrel doesn't find it |
| `ANTHROPIC_API_KEY` | Call the Claude API with this key instead of going through Claude Code |
| `CARREL_UV` | Path to `uv`, if it isn't on `PATH` |
| `CARREL_API_URL` | Use a server you started yourself instead of starting one |
| `CARREL_TOKEN` | The token that server expects, if it has one |
| `CARREL_DATA_DIR` | Data folder for a standalone server (the app passes `--data-dir`) |

## Development

```text
carrel/
├── app/                      Electron app
│   ├── electron-builder.yml  How the macOS app is packaged
│   ├── resources/icon.svg    App icon (render with `npm run icons`)
│   └── src/
│       ├── main/             Starts the server, opens the window
│       ├── preload/          Passes the server's address and token to the window
│       └── renderer/src/     React screens, by feature: books, topics, threads, library
└── server/                   Python server
    ├── packaging/            PyInstaller spec for the server bundled in the app
    ├── src/carrel/           By domain: books, topics, threads, library, search, core
    └── tests/                API flows with Claude replaced by canned answers
```

Work on the server with auto-reload, and point the app at it:

```sh
cd server && uv run carrel --data-dir .data serve --port 8765 --reload
cd app && CARREL_API_URL=http://127.0.0.1:8765 npm run dev
```

Checks (the tests make no Claude calls):

```sh
cd server && uv run pytest
cd app && npm run typecheck && npm run build
```

Build the macOS app. This freezes the server with [PyInstaller](https://pyinstaller.org) into
`server/dist/` and packages it inside the app with [electron-builder](https://www.electron.build):

```sh
cd app && npm run dist:mac      # writes dist/Carrel-<version>-arm64.dmg
```

## Roadmap

- **Signed and notarized builds**, so macOS opens Carrel without the extra step.
- **Intel Macs, Windows and Linux.** From source they should work, but so far Carrel has only been
  built and tested on Apple silicon Macs.

## License

[MIT](LICENSE) © 2026 grandimam
