"""Shared helpers: logging, timestamps, tool resolution."""
from __future__ import annotations

import logging
import os
import re
import shutil
import subprocess
from pathlib import Path

from rich.logging import RichHandler

VIDEO_EXTS = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v", ".flv", ".wmv"}


def setup_logging(level: str = "INFO") -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(message)s",
        datefmt="[%X]",
        handlers=[RichHandler(rich_tracebacks=True, show_path=False)],
    )


def find_tool(name: str, env_var: str | None = None, extra_dirs: list[Path] | None = None) -> str | None:
    """Locate an executable. Order: $env_var override → PATH → extra dirs (e.g. tools/)."""
    if env_var and (override := os.environ.get(env_var)):
        if Path(override).exists():
            return override
    on_path = shutil.which(name)
    if on_path:
        return on_path
    for d in extra_dirs or []:
        candidate = d / (name + (".exe" if os.name == "nt" else ""))
        if candidate.exists():
            return str(candidate)
        for sub in d.rglob(name + (".exe" if os.name == "nt" else "")):
            return str(sub)
    return None


def run(cmd: list[str], *, check: bool = True, capture: bool = False) -> subprocess.CompletedProcess:
    """Subprocess wrapper that doesn't pop a console window on Windows."""
    creationflags = 0
    if os.name == "nt":
        creationflags = subprocess.CREATE_NO_WINDOW  # type: ignore[attr-defined]
    return subprocess.run(
        cmd,
        check=check,
        capture_output=capture,
        text=True,
        creationflags=creationflags,
    )


def fmt_timestamp(seconds: float) -> str:
    """0.0 -> '00:00:00', 3661.5 -> '01:01:01'. Used in MD reports."""
    if seconds is None:
        seconds = 0.0
    seconds = max(0.0, float(seconds))
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


def fmt_srt_timestamp(seconds: float) -> str:
    """'00:00:00,000' style for SRT."""
    seconds = max(0.0, float(seconds or 0.0))
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds - int(seconds)) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def slugify(name: str) -> str:
    """Safe filename slug. Keep ASCII letters / digits / dashes / underscores."""
    s = re.sub(r"[^\w\-.]+", "_", name.strip())
    s = re.sub(r"_+", "_", s).strip("_.")
    return s or "video"


def discover_videos(videos_dir: Path) -> list[Path]:
    return sorted(p for p in videos_dir.iterdir() if p.is_file() and p.suffix.lower() in VIDEO_EXTS)
