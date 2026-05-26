"""Keyframe extraction. Strategies: fixed interval, scene-change, hybrid."""
from __future__ import annotations

import json
import logging
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from .audio import get_ffmpeg, probe_duration
from .config import Config
from .utils import run

log = logging.getLogger(__name__)


@dataclass
class Frame:
    index: int
    timestamp: float
    path: str  # relative to output dir
    source: str  # "interval" | "scene"


def extract_frames(cfg: Config, video: Path, out_dir: Path) -> list[Frame]:
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = out_dir / "frames.json"

    if cfg.pipeline.skip_existing and manifest.exists():
        log.info("Loading cached frame manifest")
        data = json.loads(manifest.read_text(encoding="utf-8"))
        return [Frame(**f) for f in data]

    duration = probe_duration(cfg, video)
    log.info("Video duration: %.1fs", duration)

    strategy = cfg.frames.strategy
    interval_frames: list[Frame] = []
    scene_frames: list[Frame] = []

    if strategy in ("interval", "hybrid"):
        interval_frames = _extract_interval(cfg, video, out_dir / "interval", duration)
    if strategy in ("scene", "hybrid"):
        scene_frames = _extract_scenes(cfg, video, out_dir / "scene")

    merged = _merge_frames(interval_frames, scene_frames, out_dir, cfg.frames.max_frames_per_video)

    # Paths stored relative to the VIDEO root (out_dir.parent), not the frames/ subdir.
    # OCR and report consumers join against video_out_dir, so we include "frames/" prefix.
    video_root = out_dir.parent
    rel: list[Frame] = []
    for f in merged:
        p = Path(f.path)
        try:
            f.path = str(p.relative_to(video_root).as_posix())
        except ValueError:
            f.path = str(p.as_posix())
        rel.append(f)

    manifest.write_text(json.dumps([asdict(f) for f in rel], indent=2), encoding="utf-8")
    log.info("Extracted %d frames (kept after merge/cap)", len(rel))
    return rel


def _extract_interval(cfg: Config, video: Path, out_dir: Path, duration: float) -> list[Frame]:
    out_dir.mkdir(parents=True, exist_ok=True)
    ffmpeg = get_ffmpeg(cfg)
    fps = 1.0 / max(0.001, cfg.frames.interval_seconds)
    pattern = out_dir / f"int_%05d.{cfg.frames.output_format}"

    log.info("Extracting interval frames every %.1fs (~%d frames)…",
             cfg.frames.interval_seconds, int(duration / max(0.001, cfg.frames.interval_seconds)))

    run([
        ffmpeg, "-y", "-i", str(video),
        "-vf", f"fps={fps}",
        "-q:v", str(cfg.frames.jpeg_quality),
        "-loglevel", "error",
        str(pattern),
    ])

    frames: list[Frame] = []
    for i, fp in enumerate(sorted(out_dir.glob(f"int_*.{cfg.frames.output_format}"))):
        ts = i * cfg.frames.interval_seconds
        frames.append(Frame(index=i, timestamp=ts, path=str(fp), source="interval"))
    return frames


_SCENE_RE = re.compile(r"pts_time:([\d.]+)")


def _extract_scenes(cfg: Config, video: Path, out_dir: Path) -> list[Frame]:
    out_dir.mkdir(parents=True, exist_ok=True)
    ffmpeg = get_ffmpeg(cfg)
    pattern = out_dir / f"scene_%05d.{cfg.frames.output_format}"

    log.info("Extracting scene-change frames (threshold=%.2f)…", cfg.frames.scene_threshold)

    # Two-pass: first emit frames AND timestamps via showinfo to stderr, then parse.
    proc = run([
        ffmpeg, "-y", "-i", str(video),
        "-vf", f"select='gt(scene,{cfg.frames.scene_threshold})',showinfo",
        "-vsync", "vfr",
        "-q:v", str(cfg.frames.jpeg_quality),
        "-loglevel", "info",
        str(pattern),
    ], capture=True, check=False)

    timestamps = [float(m) for m in _SCENE_RE.findall(proc.stderr or "")]
    images = sorted(out_dir.glob(f"scene_*.{cfg.frames.output_format}"))

    frames: list[Frame] = []
    for i, fp in enumerate(images):
        ts = timestamps[i] if i < len(timestamps) else 0.0
        frames.append(Frame(index=i, timestamp=ts, path=str(fp), source="scene"))
    return frames


def _merge_frames(
    a: list[Frame], b: list[Frame], out_dir: Path, cap: int
) -> list[Frame]:
    """Sort by timestamp, drop near-duplicates (< 3s apart), then reindex."""
    combined = sorted([*a, *b], key=lambda f: f.timestamp)
    deduped: list[Frame] = []
    for f in combined:
        if deduped and (f.timestamp - deduped[-1].timestamp) < 3.0:
            continue
        deduped.append(f)
    if len(deduped) > cap:
        # Keep evenly distributed subset
        step = len(deduped) / cap
        deduped = [deduped[int(i * step)] for i in range(cap)]
    for i, f in enumerate(deduped):
        f.index = i
    return deduped
