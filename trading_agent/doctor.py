"""`doctor` command — verifies the local install is wired up correctly.

We check, in order: Python version, required Python packages, ffmpeg+ffprobe,
Tesseract + Hindi language pack, Whisper model availability (downloaded yet?),
Ollama (only if vision is enabled).
"""
from __future__ import annotations

import importlib
import os
import sys
from dataclasses import dataclass
from pathlib import Path

from rich.console import Console
from rich.table import Table

from .config import Config
from .utils import find_tool

console = Console()


@dataclass
class Check:
    name: str
    ok: bool
    detail: str
    fix: str = ""


def _check_python() -> Check:
    v = sys.version_info
    ok = v.major == 3 and v.minor >= 10
    return Check(
        name="Python 3.10+",
        ok=ok,
        detail=f"{v.major}.{v.minor}.{v.micro}",
        fix="Install Python 3.10 or newer from python.org",
    )


def _check_packages() -> Check:
    required = ["faster_whisper", "ffmpeg", "cv2", "pytesseract",
                "PIL", "yaml", "typer", "rich", "tqdm", "ollama"]
    missing: list[str] = []
    for mod in required:
        try:
            importlib.import_module(mod)
        except ImportError:
            missing.append(mod)
    return Check(
        name="Python packages",
        ok=not missing,
        detail="all present" if not missing else f"missing: {', '.join(missing)}",
        fix="pip install -r requirements.txt",
    )


def _check_ffmpeg(cfg: Config) -> Check:
    p = find_tool("ffmpeg", env_var="FFMPEG_BIN", extra_dirs=[cfg.paths.tools_dir])
    return Check(
        name="ffmpeg",
        ok=p is not None,
        detail=p or "not found",
        fix="winget install Gyan.FFmpeg  (then restart shell)",
    )


def _check_ffprobe(cfg: Config) -> Check:
    p = find_tool("ffprobe", env_var="FFPROBE_BIN", extra_dirs=[cfg.paths.tools_dir])
    return Check(
        name="ffprobe",
        ok=p is not None,
        detail=p or "not found",
        fix="Ships with ffmpeg — winget install Gyan.FFmpeg",
    )


def _check_tesseract(cfg: Config) -> Check:
    p = find_tool("tesseract", env_var="TESSERACT_BIN", extra_dirs=[cfg.paths.tools_dir])
    if not p:
        return Check(
            name="tesseract",
            ok=False,
            detail="not found",
            fix="winget install UB-Mannheim.TesseractOCR",
        )
    # Check Hindi language pack
    tessdata_candidates = [
        Path(p).parent / "tessdata",
        Path(p).parent.parent / "tessdata",
        Path(os.environ.get("TESSDATA_PREFIX", "")) if os.environ.get("TESSDATA_PREFIX") else None,
    ]
    has_hin = False
    for c in tessdata_candidates:
        if c and (c / "hin.traineddata").exists():
            has_hin = True
            break
    if not has_hin:
        return Check(
            name="tesseract (with Hindi)",
            ok=False,
            detail=f"binary found at {p} but Hindi pack missing",
            fix=("Download hin.traineddata from\n"
                 "  https://github.com/tesseract-ocr/tessdata/raw/main/hin.traineddata\n"
                 "and place it in the tessdata folder next to tesseract.exe"),
        )
    return Check(name="tesseract (with Hindi)", ok=True, detail=p)


def _check_whisper_model(cfg: Config) -> Check:
    model = cfg.transcription.model
    cache_dir = cfg.paths.models_dir
    # faster-whisper downloads to download_root/models--Systran--faster-whisper-<size>/
    target = cache_dir / f"models--Systran--faster-whisper-{model}"
    if target.exists():
        return Check(
            name=f"Whisper model '{model}'",
            ok=True,
            detail=str(target),
        )
    return Check(
        name=f"Whisper model '{model}'",
        ok=False,
        detail="not downloaded yet",
        fix="Will auto-download on first run (needs internet, ~75MB–3GB depending on size)",
    )


def _check_ollama(cfg: Config) -> Check:
    if not cfg.vision.enabled:
        return Check(name="Ollama (vision)", ok=True, detail="disabled in config")
    try:
        import ollama
        client = ollama.Client(host=cfg.vision.ollama_host)
        client.list()
    except Exception as exc:
        return Check(
            name="Ollama (vision)",
            ok=False,
            detail=str(exc),
            fix=(f"Install Ollama from ollama.com, then:\n"
                 f"  ollama pull {cfg.vision.model}"),
        )
    return Check(name="Ollama (vision)", ok=True, detail=f"reachable at {cfg.vision.ollama_host}")


def run_doctor(cfg: Config) -> bool:
    checks = [
        _check_python(),
        _check_packages(),
        _check_ffmpeg(cfg),
        _check_ffprobe(cfg),
        _check_tesseract(cfg),
        _check_whisper_model(cfg),
        _check_ollama(cfg),
    ]

    table = Table(title="Trading Video Agent · Doctor", show_lines=False)
    table.add_column("Check", style="bold")
    table.add_column("Status")
    table.add_column("Detail", overflow="fold")

    for c in checks:
        table.add_row(
            c.name,
            "[green]OK[/green]" if c.ok else "[red]FAIL[/red]",
            c.detail,
        )
    console.print(table)

    fails = [c for c in checks if not c.ok]
    if fails:
        console.print("\n[red bold]Action required:[/red bold]")
        for c in fails:
            if c.fix:
                console.print(f"  · {c.name}:")
                for line in c.fix.splitlines():
                    console.print(f"      {line}")
        return False
    console.print("\n[green bold]All checks passed.[/green bold] You can run: [bold]python -m trading_agent run[/bold]")
    return True
