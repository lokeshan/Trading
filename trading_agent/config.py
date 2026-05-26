"""Config loading. Single source of truth = config.yaml at the project root."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@dataclass
class Paths:
    videos_dir: Path
    output_dir: Path
    models_dir: Path
    tools_dir: Path


@dataclass
class TranscriptionCfg:
    model: str = "small"
    device: str = "auto"
    compute_type: str = "auto"
    source_language: str | None = "hi"
    beam_size: int = 5
    vad_filter: bool = True
    word_timestamps: bool = True


@dataclass
class FramesCfg:
    strategy: str = "hybrid"
    interval_seconds: float = 15.0
    scene_threshold: float = 0.30
    max_frames_per_video: int = 400
    output_format: str = "jpg"
    jpeg_quality: int = 4


@dataclass
class OcrCfg:
    enabled: bool = True
    languages: str = "eng+hin"
    preprocess: bool = True
    min_text_length: int = 4


@dataclass
class VisionCfg:
    enabled: bool = False
    ollama_host: str = "http://localhost:11434"
    model: str = "llava:7b"
    every_nth_frame: int = 3
    prompt: str = ""


@dataclass
class ReportCfg:
    section_target_seconds: float = 90.0
    include_hindi: bool = True
    include_english: bool = True
    include_frame_thumbnails: bool = True
    embed_frames_as: str = "relative"


@dataclass
class PipelineCfg:
    skip_existing: bool = True
    parallel_videos: int = 1
    log_level: str = "INFO"


@dataclass
class Config:
    paths: Paths
    transcription: TranscriptionCfg = field(default_factory=TranscriptionCfg)
    frames: FramesCfg = field(default_factory=FramesCfg)
    ocr: OcrCfg = field(default_factory=OcrCfg)
    vision: VisionCfg = field(default_factory=VisionCfg)
    report: ReportCfg = field(default_factory=ReportCfg)
    pipeline: PipelineCfg = field(default_factory=PipelineCfg)

    @property
    def project_root(self) -> Path:
        return PROJECT_ROOT


def _resolve(root: Path, p: str | os.PathLike) -> Path:
    path = Path(p)
    return path if path.is_absolute() else (root / path).resolve()


def load_config(config_path: str | os.PathLike | None = None) -> Config:
    load_dotenv(PROJECT_ROOT / ".env", override=False)
    cfg_path = Path(config_path) if config_path else PROJECT_ROOT / "config.yaml"
    if not cfg_path.exists():
        raise FileNotFoundError(f"Config file not found: {cfg_path}")
    raw: dict[str, Any] = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}

    paths_raw = raw.get("paths", {})
    paths = Paths(
        videos_dir=_resolve(PROJECT_ROOT, paths_raw.get("videos_dir", "videos")),
        output_dir=_resolve(PROJECT_ROOT, paths_raw.get("output_dir", "output")),
        models_dir=_resolve(PROJECT_ROOT, paths_raw.get("models_dir", "models")),
        tools_dir=_resolve(PROJECT_ROOT, paths_raw.get("tools_dir", "tools")),
    )
    for p in (paths.videos_dir, paths.output_dir, paths.models_dir, paths.tools_dir):
        p.mkdir(parents=True, exist_ok=True)

    return Config(
        paths=paths,
        transcription=TranscriptionCfg(**raw.get("transcription", {})),
        frames=FramesCfg(**raw.get("frames", {})),
        ocr=OcrCfg(**raw.get("ocr", {})),
        vision=VisionCfg(**raw.get("vision", {})),
        report=ReportCfg(**raw.get("report", {})),
        pipeline=PipelineCfg(**raw.get("pipeline", {})),
    )
