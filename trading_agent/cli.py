"""CLI entry point.

Usage:
  python -m trading_agent doctor               # verify install
  python -m trading_agent run                  # process every video in videos/
  python -m trading_agent run --only foo.mp4   # process specific files only
  python -m trading_agent list                 # show what's in videos/ and output/
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from .config import load_config
from .doctor import run_doctor
from .pipeline import run_all
from .utils import discover_videos, setup_logging, slugify

app = typer.Typer(add_completion=False, no_args_is_help=True, help="Trading Video Analysis Agent")
console = Console()
log = logging.getLogger("trading_agent")


@app.callback()
def _init(
    config: Annotated[Path | None, typer.Option("--config", "-c", help="Path to config.yaml")] = None,
    log_level: Annotated[str | None, typer.Option("--log-level", help="DEBUG|INFO|WARNING|ERROR")] = None,
) -> None:
    cfg = load_config(config)
    if log_level:
        cfg.pipeline.log_level = log_level
    setup_logging(cfg.pipeline.log_level)
    _init.cfg = cfg  # type: ignore[attr-defined]


def _cfg():
    return _init.cfg  # type: ignore[attr-defined]


@app.command()
def doctor() -> None:
    """Verify your local install (Python, ffmpeg, Tesseract, Whisper, Ollama)."""
    ok = run_doctor(_cfg())
    raise typer.Exit(code=0 if ok else 1)


@app.command(name="list")
def list_cmd() -> None:
    """List videos in videos/ and reports already in output/."""
    cfg = _cfg()
    videos = discover_videos(cfg.paths.videos_dir)

    t = Table(title=f"Videos · {cfg.paths.videos_dir}")
    t.add_column("#", style="dim")
    t.add_column("File")
    t.add_column("Size (MB)", justify="right")
    t.add_column("Report?")
    for i, v in enumerate(videos, 1):
        report = cfg.paths.output_dir / slugify(v.stem) / "REPORT.md"
        t.add_row(
            str(i), v.name, f"{v.stat().st_size / 1024 / 1024:.1f}",
            "[green]yes[/green]" if report.exists() else "[yellow]no[/yellow]",
        )
    console.print(t)
    if not videos:
        console.print(f"[yellow]No videos in {cfg.paths.videos_dir}. Drop .mp4/.mkv/.mov/... files there.[/yellow]")


@app.command()
def run(
    only: Annotated[list[str] | None, typer.Option("--only", help="Restrict to filenames (repeatable)")] = None,
) -> None:
    """Process every video in videos/ and write reports to output/."""
    cfg = _cfg()
    runs = run_all(cfg, only=only)
    if not runs:
        console.print("[yellow]Nothing processed.[/yellow]")
        return
    t = Table(title="Pipeline summary")
    t.add_column("Video")
    t.add_column("Report")
    t.add_column("Elapsed", justify="right")
    for r in runs:
        t.add_row(r.video.name, str(r.report_md), f"{r.elapsed_s:.1f}s")
    console.print(t)


@app.command()
def clean(
    yes: Annotated[bool, typer.Option("--yes", "-y", help="Skip confirmation")] = False,
) -> None:
    """Delete everything under output/ (does NOT touch videos/ or models/)."""
    import shutil
    cfg = _cfg()
    if not cfg.paths.output_dir.exists():
        console.print("Nothing to clean.")
        return
    if not yes:
        typer.confirm(f"Delete all contents of {cfg.paths.output_dir}?", abort=True)
    for item in cfg.paths.output_dir.iterdir():
        if item.name == ".gitkeep":
            continue
        if item.is_dir():
            shutil.rmtree(item)
        else:
            item.unlink()
    console.print("[green]output/ cleaned.[/green]")


if __name__ == "__main__":
    app()
