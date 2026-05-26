"""Hindi transcription + English translation via faster-whisper.

Two passes:
  1. transcribe in Hindi (source_language='hi', task='transcribe')
  2. translate to English (task='translate' — Whisper does X→en natively)

We persist:
  - hindi_segments.json   structured segments (timestamps + text + words)
  - english_segments.json same shape, translated
  - hindi.srt / english.srt
  - hindi.txt / english.txt
"""
from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .config import Config
from .utils import fmt_srt_timestamp

log = logging.getLogger(__name__)


@dataclass
class Word:
    start: float
    end: float
    word: str
    probability: float = 0.0


@dataclass
class Segment:
    id: int
    start: float
    end: float
    text: str
    words: list[Word] = field(default_factory=list)


@dataclass
class TranscriptionResult:
    language: str
    duration: float
    segments: list[Segment]

    def to_dict(self) -> dict:
        return {
            "language": self.language,
            "duration": self.duration,
            "segments": [
                {**asdict(s), "words": [asdict(w) for w in s.words]} for s in self.segments
            ],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "TranscriptionResult":
        segs = [
            Segment(
                id=s["id"], start=s["start"], end=s["end"], text=s["text"],
                words=[Word(**w) for w in s.get("words", [])],
            )
            for s in data.get("segments", [])
        ]
        return cls(language=data["language"], duration=data["duration"], segments=segs)


_model_cache: dict[tuple, object] = {}


def _get_model(cfg: Config):
    from faster_whisper import WhisperModel  # lazy import — heavy

    key = (cfg.transcription.model, cfg.transcription.device, cfg.transcription.compute_type)
    if key in _model_cache:
        return _model_cache[key]

    log.info("Loading Whisper model %s (device=%s, compute=%s)…",
             cfg.transcription.model, cfg.transcription.device, cfg.transcription.compute_type)
    model = WhisperModel(
        cfg.transcription.model,
        device=cfg.transcription.device,
        compute_type=cfg.transcription.compute_type,
        download_root=str(cfg.paths.models_dir),
    )
    _model_cache[key] = model
    return model


def _run_whisper(cfg: Config, audio: Path, task: str) -> TranscriptionResult:
    model = _get_model(cfg)
    log.info("Running Whisper (%s) on %s …", task, audio.name)
    segments_iter, info = model.transcribe(
        str(audio),
        task=task,                     # "transcribe" | "translate"
        language=cfg.transcription.source_language,
        beam_size=cfg.transcription.beam_size,
        vad_filter=cfg.transcription.vad_filter,
        word_timestamps=cfg.transcription.word_timestamps,
    )
    segments: list[Segment] = []
    for i, seg in enumerate(segments_iter):
        words = [
            Word(start=w.start or 0.0, end=w.end or 0.0, word=w.word, probability=w.probability or 0.0)
            for w in (seg.words or [])
        ]
        segments.append(Segment(id=i, start=seg.start, end=seg.end, text=seg.text.strip(), words=words))
    return TranscriptionResult(language=info.language, duration=info.duration, segments=segments)


def transcribe(cfg: Config, audio: Path, out_dir: Path) -> tuple[TranscriptionResult, TranscriptionResult]:
    """Return (hindi_result, english_result). Caches to disk."""
    out_dir.mkdir(parents=True, exist_ok=True)
    hi_json = out_dir / "hindi_segments.json"
    en_json = out_dir / "english_segments.json"

    hi_result: TranscriptionResult | None = None
    en_result: TranscriptionResult | None = None

    if cfg.pipeline.skip_existing and hi_json.exists():
        log.info("Loading cached Hindi transcript")
        hi_result = TranscriptionResult.from_dict(json.loads(hi_json.read_text(encoding="utf-8")))
    if cfg.pipeline.skip_existing and en_json.exists():
        log.info("Loading cached English transcript")
        en_result = TranscriptionResult.from_dict(json.loads(en_json.read_text(encoding="utf-8")))

    if hi_result is None:
        hi_result = _run_whisper(cfg, audio, task="transcribe")
        hi_json.write_text(json.dumps(hi_result.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    if en_result is None:
        en_result = _run_whisper(cfg, audio, task="translate")
        en_json.write_text(json.dumps(en_result.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")

    _write_srt(hi_result, out_dir / "hindi.srt")
    _write_srt(en_result, out_dir / "english.srt")
    (out_dir / "hindi.txt").write_text(
        "\n".join(s.text for s in hi_result.segments), encoding="utf-8")
    (out_dir / "english.txt").write_text(
        "\n".join(s.text for s in en_result.segments), encoding="utf-8")

    return hi_result, en_result


def _write_srt(result: TranscriptionResult, out_path: Path) -> None:
    lines: list[str] = []
    for i, seg in enumerate(result.segments, start=1):
        lines.append(str(i))
        lines.append(f"{fmt_srt_timestamp(seg.start)} --> {fmt_srt_timestamp(seg.end)}")
        lines.append(seg.text.strip())
        lines.append("")
    out_path.write_text("\n".join(lines), encoding="utf-8")
