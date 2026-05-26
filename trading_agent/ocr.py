"""Tesseract OCR over extracted frames. Captures on-screen text — chart
labels, price levels, slide titles, indicator names, watermarks."""
from __future__ import annotations

import json
import logging
import os
from dataclasses import asdict, dataclass
from pathlib import Path

from .config import Config
from .frames import Frame
from .utils import find_tool

log = logging.getLogger(__name__)


@dataclass
class OcrResult:
    frame_index: int
    timestamp: float
    text: str
    lines: list[str]


def _configure_tesseract(cfg: Config) -> None:
    import pytesseract
    bin_path = find_tool("tesseract", env_var="TESSERACT_BIN", extra_dirs=[cfg.paths.tools_dir])
    if not bin_path:
        raise RuntimeError(
            "Tesseract not found. Install it via:\n"
            "  winget install UB-Mannheim.TesseractOCR\n"
            "Make sure to add Hindi language pack (hin.traineddata)."
        )
    pytesseract.pytesseract.tesseract_cmd = bin_path

    # If user installed via UB-Mannheim, tessdata sits next to the binary.
    tessdata_candidates = [
        Path(bin_path).parent / "tessdata",
        Path(bin_path).parent.parent / "tessdata",
    ]
    for cand in tessdata_candidates:
        if cand.exists() and not os.environ.get("TESSDATA_PREFIX"):
            os.environ["TESSDATA_PREFIX"] = str(cand)
            break


def _preprocess(img_path: Path):
    import cv2
    img = cv2.imread(str(img_path))
    if img is None:
        return None
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    # Upscale small UI text to help Tesseract
    h, w = gray.shape
    if max(h, w) < 1280:
        scale = 1280 / max(h, w)
        gray = cv2.resize(gray, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_CUBIC)
    # Light denoise + adaptive threshold — works well for slides / charts with text
    gray = cv2.bilateralFilter(gray, 5, 60, 60)
    return gray


def ocr_frames(cfg: Config, frames: list[Frame], video_out_dir: Path) -> list[OcrResult]:
    out_path = video_out_dir / "ocr.json"
    if cfg.pipeline.skip_existing and out_path.exists():
        log.info("Loading cached OCR results")
        return [OcrResult(**r) for r in json.loads(out_path.read_text(encoding="utf-8"))]

    if not cfg.ocr.enabled:
        log.info("OCR disabled in config; skipping")
        return []

    _configure_tesseract(cfg)
    import pytesseract
    from tqdm import tqdm

    results: list[OcrResult] = []
    log.info("Running OCR on %d frames (lang=%s)…", len(frames), cfg.ocr.languages)

    for f in tqdm(frames, desc="OCR", unit="frame"):
        frame_path = video_out_dir / f.path
        if not frame_path.exists():
            continue
        try:
            if cfg.ocr.preprocess:
                img = _preprocess(frame_path)
                if img is None:
                    continue
                text = pytesseract.image_to_string(img, lang=cfg.ocr.languages)
            else:
                text = pytesseract.image_to_string(str(frame_path), lang=cfg.ocr.languages)
        except Exception as exc:  # noqa: BLE001 — log + continue, OCR failures shouldn't kill pipeline
            log.warning("OCR failed on %s: %s", frame_path.name, exc)
            continue

        cleaned = _clean_text(text)
        lines = [ln for ln in cleaned.splitlines() if len(ln.strip()) >= cfg.ocr.min_text_length]
        if not lines:
            continue
        results.append(OcrResult(
            frame_index=f.index,
            timestamp=f.timestamp,
            text="\n".join(lines),
            lines=lines,
        ))

    out_path.write_text(json.dumps([asdict(r) for r in results], ensure_ascii=False, indent=2),
                        encoding="utf-8")
    log.info("OCR produced text for %d/%d frames", len(results), len(frames))
    return results


def _clean_text(text: str) -> str:
    # Collapse runs of whitespace per line, strip junk-only lines
    out_lines: list[str] = []
    for ln in text.splitlines():
        s = " ".join(ln.split())
        if not s:
            continue
        # Drop lines that are mostly punctuation / garbage
        letters = sum(1 for c in s if c.isalnum())
        if letters < 2:
            continue
        out_lines.append(s)
    return "\n".join(out_lines)
