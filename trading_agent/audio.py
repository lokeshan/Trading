"""Audio extraction via ffmpeg. We pull 16kHz mono PCM — what Whisper wants."""
from __future__ import annotations

import logging
from pathlib import Path

from .config import Config
from .utils import find_tool, run

log = logging.getLogger(__name__)


def get_ffmpeg(cfg: Config) -> str:
    bin_path = find_tool(
        "ffmpeg",
        env_var="FFMPEG_BIN",
        extra_dirs=[cfg.paths.tools_dir],
    )
    if not bin_path:
        raise RuntimeError(
            "ffmpeg not found. Install it (winget install Gyan.FFmpeg) or run setup.ps1."
        )
    return bin_path


def get_ffprobe(cfg: Config) -> str:
    bin_path = find_tool(
        "ffprobe",
        env_var="FFPROBE_BIN",
        extra_dirs=[cfg.paths.tools_dir],
    )
    if not bin_path:
        raise RuntimeError("ffprobe not found. It usually ships with ffmpeg.")
    return bin_path


def probe_duration(cfg: Config, video: Path) -> float:
    ffprobe = get_ffprobe(cfg)
    out = run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(video)],
        capture=True,
    )
    try:
        return float(out.stdout.strip())
    except ValueError:
        return 0.0


def extract_audio(cfg: Config, video: Path, out_wav: Path) -> Path:
    """Extract 16kHz mono WAV. Idempotent if cfg.pipeline.skip_existing."""
    if cfg.pipeline.skip_existing and out_wav.exists() and out_wav.stat().st_size > 0:
        log.info("Audio already extracted: %s", out_wav.name)
        return out_wav

    ffmpeg = get_ffmpeg(cfg)
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    log.info("Extracting audio: %s -> %s", video.name, out_wav.name)
    run([
        ffmpeg, "-y", "-i", str(video),
        "-vn",                # no video
        "-ac", "1",           # mono
        "-ar", "16000",       # 16kHz — Whisper's native sample rate
        "-c:a", "pcm_s16le",  # uncompressed PCM
        "-loglevel", "error",
        str(out_wav),
    ])
    return out_wav
