"""Runtime settings, read once from the environment.

The Electron shell sets these when it spawns the server; for standalone runs
the CLI flags in ``carrel.__main__`` override them.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _default_data_dir() -> Path:
    return Path(os.environ.get("CARREL_DATA_DIR", Path.cwd() / ".data"))


@dataclass
class Settings:
    data_dir: Path = field(default_factory=_default_data_dir)
    # Shared secret the Electron shell passes in; every API call must carry it.
    # Empty means no check (standalone development only).
    token: str = field(default_factory=lambda: os.environ.get("CARREL_TOKEN", ""))
    model: str = field(default_factory=lambda: os.environ.get("CARREL_MODEL", "claude-opus-5-5"))
    # With a key, Claude is called through the API; without one, through Claude Code.
    api_key: str = field(default_factory=lambda: os.environ.get("ANTHROPIC_API_KEY", "").strip())
    # Claude Code's `claude`, when it isn't on PATH or in one of the usual places.
    claude_path: str = field(default_factory=lambda: os.environ.get("CARREL_CLAUDE", ""))

    @property
    def db_path(self) -> Path:
        return self.data_dir / "carrel.db"


settings = Settings()
