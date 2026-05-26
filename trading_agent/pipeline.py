"""Per-video orchestration: audio -> transcripts -> frames -> OCR -> vision -> report."""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from pathlib import Path

from .audio import extract_audio
from .config import Config
from .frames import extract_frames
from .ocr import ocr_frames
from .report import build_sections, write_report
from .transcribe import transcribe
from .utils import discover_videos, slugify
from .vision import describe_frames

log = logging.getLogger(__name__)


@dataclass
class VideoRun:
    video: Path
    out_dir: Path
    report_md: Path
    elapsed_s: float


def _video_out_dir(cfg: Config, video: Path) -> Path:
    return cfg.paths.output_dir / slugify(video.stem)


def process_video(cfg: Config, video: Path) -> VideoRun:
    t0 = time.time()
    out_dir = _video_out_dir(cfg, video)
    out_dir.mkdir(parents=True, exist_ok=True)
    log.info("=" * 72)
    log.info("Processing: %s", video.name)
    log.info("Output dir: %s", out_dir)
    log.info("=" * 72)

    # 1. audio
    audio = extract_audio(cfg, video, out_dir / "audio.wav")

    # 2. transcripts (Hindi + English translation)
    transcripts_dir = out_dir / "transcripts"
    hi, en = transcribe(cfg, audio, transcripts_dir)
    log.info("Hindi segments: %d | English segments: %d", len(hi.segments), len(en.segments))

    # 3. frames
    frames_dir = out_dir / "frames"
    frames = extract_frames(cfg, video, frames_dir)

    # 4. OCR
    ocr_results = ocr_frames(cfg, frames, out_dir)

    # 5. Vision (optional)
    vision_results = describe_frames(cfg, frames, out_dir)

    # 6. Build sections + write MD
    sections = build_sections(cfg, hi, en, frames, ocr_results, vision_results)
    report_md = write_report(cfg, video.stem, out_dir, hi, en, frames, sections)

    elapsed = time.time() - t0
    log.info("Done in %.1fs → %s", elapsed, report_md)
    return VideoRun(video=video, out_dir=out_dir, report_md=report_md, elapsed_s=elapsed)


def run_all(cfg: Config, only: list[str] | None = None) -> list[VideoRun]:
    videos = discover_videos(cfg.paths.videos_dir)
    if only:
        wanted = {Path(o).name.lower() for o in only}
        videos = [v for v in videos if v.name.lower() in wanted]
    if not videos:
        log.warning("No videos found in %s", cfg.paths.videos_dir)
        return []

    log.info("Found %d video(s) to process", len(videos))
    runs: list[VideoRun] = []
    for v in videos:
        try:
            runs.append(process_video(cfg, v))
        except Exception as exc:  # noqa: BLE001 — keep going if one video fails
            log.exception("Failed processing %s: %s", v.name, exc)
    return runs
