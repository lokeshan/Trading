"""Synthesize per-video Markdown report from transcripts + OCR + vision.

The output is *deterministic* — we don't call any LLM. The transcript drives
section boundaries; frames + OCR are inserted aligned by timestamp.

Layout per video:
  output/<slug>/
    REPORT.md              <- the readable artifact
    sections.json          <- structured form (for downstream rule-mining)
    frames/, ocr.json, vision.json, transcripts/* (already written by other steps)
"""
from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .config import Config
from .frames import Frame
from .keywords import ConceptHit, detect_concepts
from .ocr import OcrResult
from .transcribe import Segment, TranscriptionResult
from .utils import fmt_timestamp
from .vision import VisionResult

log = logging.getLogger(__name__)


@dataclass
class Section:
    index: int
    start: float
    end: float
    hindi_text: str
    english_text: str
    frame_indices: list[int] = field(default_factory=list)
    ocr_snippets: list[str] = field(default_factory=list)
    vision_snippets: list[str] = field(default_factory=list)
    concepts: list[ConceptHit] = field(default_factory=list)


def _chunk_segments(segments: list[Segment], target_seconds: float) -> list[tuple[float, float, list[Segment]]]:
    """Greedy chunking: accumulate segments until duration >= target,
    then close the chunk on the next natural sentence-ish boundary."""
    chunks: list[tuple[float, float, list[Segment]]] = []
    current: list[Segment] = []
    chunk_start: float | None = None
    for seg in segments:
        if chunk_start is None:
            chunk_start = seg.start
        current.append(seg)
        if (seg.end - chunk_start) >= target_seconds:
            chunks.append((chunk_start, seg.end, current))
            current = []
            chunk_start = None
    if current and chunk_start is not None:
        chunks.append((chunk_start, current[-1].end, current))
    return chunks


def build_sections(
    cfg: Config,
    hi: TranscriptionResult,
    en: TranscriptionResult,
    frames: list[Frame],
    ocrs: list[OcrResult],
    visions: list[VisionResult],
) -> list[Section]:
    sections: list[Section] = []
    target = cfg.report.section_target_seconds

    hi_chunks = _chunk_segments(hi.segments, target)

    # Pre-index aligned data for fast lookup
    ocr_by_idx = {r.frame_index: r for r in ocrs}
    vis_by_idx = {r.frame_index: r for r in visions}

    for i, (start, end, hi_segs) in enumerate(hi_chunks):
        # Pull English segments whose midpoint overlaps the window
        en_segs = [
            s for s in en.segments
            if ((s.start + s.end) / 2.0) >= start and ((s.start + s.end) / 2.0) <= end
        ]
        hi_text = " ".join(s.text.strip() for s in hi_segs).strip()
        en_text = " ".join(s.text.strip() for s in en_segs).strip()

        in_window = [f for f in frames if start <= f.timestamp <= end]
        frame_idxs = [f.index for f in in_window]

        ocr_snips: list[str] = []
        for f in in_window:
            r = ocr_by_idx.get(f.index)
            if r and r.text:
                ocr_snips.append(r.text)

        vis_snips: list[str] = []
        for f in in_window:
            r = vis_by_idx.get(f.index)
            if r and r.description:
                vis_snips.append(r.description)

        combined_for_concepts = " ".join([en_text, hi_text, *ocr_snips, *vis_snips])
        concepts = detect_concepts(combined_for_concepts)

        sections.append(Section(
            index=i,
            start=start,
            end=end,
            hindi_text=hi_text,
            english_text=en_text,
            frame_indices=frame_idxs,
            ocr_snippets=ocr_snips,
            vision_snippets=vis_snips,
            concepts=concepts,
        ))
    return sections


def write_report(
    cfg: Config,
    video_name: str,
    video_out_dir: Path,
    hi: TranscriptionResult,
    en: TranscriptionResult,
    frames: list[Frame],
    sections: list[Section],
) -> Path:
    md = _format_markdown(cfg, video_name, hi, en, frames, sections)
    out_md = video_out_dir / "REPORT.md"
    out_md.write_text(md, encoding="utf-8")

    # Persist structured form for downstream rule-mining
    sections_json = video_out_dir / "sections.json"
    sections_json.write_text(
        json.dumps(
            [{**asdict(s), "concepts": [asdict(c) for c in s.concepts]} for s in sections],
            ensure_ascii=False, indent=2,
        ),
        encoding="utf-8",
    )
    log.info("Report written: %s", out_md)
    return out_md


def _format_markdown(
    cfg: Config,
    video_name: str,
    hi: TranscriptionResult,
    en: TranscriptionResult,
    frames: list[Frame],
    sections: list[Section],
) -> str:
    frames_by_idx = {f.index: f for f in frames}

    # ----- Top summary -----
    total_concepts = detect_concepts(" ".join(
        (s.english_text + " " + s.hindi_text + " " + " ".join(s.ocr_snippets)) for s in sections
    ))

    lines: list[str] = []
    lines.append(f"# Trading Video Analysis — {video_name}")
    lines.append("")
    lines.append("## Overview")
    lines.append("")
    lines.append(f"- **Duration:** {fmt_timestamp(hi.duration)} ({hi.duration:.1f}s)")
    lines.append(f"- **Source language:** `{hi.language}`")
    lines.append(f"- **Sections:** {len(sections)}")
    lines.append(f"- **Frames analyzed:** {len(frames)}")
    lines.append("")

    if total_concepts:
        lines.append("### Top concepts taught (by mention count)")
        lines.append("")
        lines.append("| Concept | Mentions |")
        lines.append("|---|---|")
        for c in total_concepts[:25]:
            lines.append(f"| {c.concept} | {c.count} |")
        lines.append("")

    # ----- Table of contents -----
    lines.append("## Table of contents")
    lines.append("")
    for s in sections:
        head_concepts = ", ".join(c.concept for c in s.concepts[:3]) or "—"
        anchor = f"section-{s.index + 1}"
        lines.append(f"- [{fmt_timestamp(s.start)} → {fmt_timestamp(s.end)}](#{anchor}) — {head_concepts}")
    lines.append("")

    # ----- Sections -----
    for s in sections:
        anchor = f"section-{s.index + 1}"
        lines.append(f'<a id="{anchor}"></a>')
        lines.append(f"## Section {s.index + 1} · {fmt_timestamp(s.start)} → {fmt_timestamp(s.end)}")
        lines.append("")

        if s.concepts:
            chips = " · ".join(f"`{c.concept}` ×{c.count}" for c in s.concepts[:8])
            lines.append(f"**Concepts:** {chips}")
            lines.append("")

        if cfg.report.include_english and s.english_text:
            lines.append("### English (Whisper translation)")
            lines.append("")
            lines.append("> " + s.english_text.replace("\n", "\n> "))
            lines.append("")

        if cfg.report.include_hindi and s.hindi_text:
            lines.append("### हिन्दी (Hindi transcript)")
            lines.append("")
            lines.append("> " + s.hindi_text.replace("\n", "\n> "))
            lines.append("")

        # Frames in this section
        if s.frame_indices and cfg.report.include_frame_thumbnails:
            lines.append("### Frames")
            lines.append("")
            for idx in s.frame_indices:
                f = frames_by_idx.get(idx)
                if not f:
                    continue
                path = _frame_md_path(cfg, f.path)
                lines.append(f"![t={fmt_timestamp(f.timestamp)}]({path})")
                lines.append(f"<sub>frame #{f.index} · t={fmt_timestamp(f.timestamp)} · src={f.source}</sub>")
                lines.append("")

        # OCR text
        if s.ocr_snippets:
            lines.append("### On-screen text (OCR)")
            lines.append("")
            for snip in s.ocr_snippets:
                lines.append("```")
                lines.append(snip)
                lines.append("```")
            lines.append("")

        # Vision descriptions
        if s.vision_snippets:
            lines.append("### Visual analysis")
            lines.append("")
            for desc in s.vision_snippets:
                lines.append(f"- {desc}")
            lines.append("")

        lines.append("---")
        lines.append("")

    # ----- Footer pointers -----
    lines.append("## Raw artifacts")
    lines.append("")
    lines.append("- `transcripts/hindi.srt` — timed Hindi subtitles")
    lines.append("- `transcripts/english.srt` — timed English translation")
    lines.append("- `transcripts/hindi_segments.json` — word-level Hindi timings")
    lines.append("- `transcripts/english_segments.json` — word-level English timings")
    lines.append("- `frames.json` — frame manifest")
    lines.append("- `ocr.json` — per-frame OCR results")
    lines.append("- `vision.json` — per-frame vision-LLM descriptions (if enabled)")
    lines.append("- `sections.json` — structured form of this report")
    lines.append("")
    return "\n".join(lines)


def _frame_md_path(cfg: Config, frame_rel_path: str) -> str:
    """Format the path placed inside the MD image tag."""
    if cfg.report.embed_frames_as == "absolute":
        return frame_rel_path
    # relative & none both behave as relative inside the per-video folder
    return frame_rel_path
