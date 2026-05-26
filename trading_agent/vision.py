"""Optional: vision-LLM frame description via local Ollama (LLaVA / BakLLaVA).
Off by default. When on, runs only on a sampled subset to keep wall-time sane."""
from __future__ import annotations

import base64
import json
import logging
from dataclasses import asdict, dataclass
from pathlib import Path

from .config import Config
from .frames import Frame

log = logging.getLogger(__name__)


@dataclass
class VisionResult:
    frame_index: int
    timestamp: float
    description: str


def describe_frames(cfg: Config, frames: list[Frame], video_out_dir: Path) -> list[VisionResult]:
    out_path = video_out_dir / "vision.json"
    if cfg.pipeline.skip_existing and out_path.exists():
        log.info("Loading cached vision descriptions")
        return [VisionResult(**r) for r in json.loads(out_path.read_text(encoding="utf-8"))]

    if not cfg.vision.enabled:
        log.info("Vision LLM disabled; skipping")
        return []

    try:
        import ollama
    except ImportError as exc:
        raise RuntimeError("`ollama` python package missing. pip install ollama.") from exc

    client = ollama.Client(host=cfg.vision.ollama_host)

    # Sanity check that the model is pulled locally
    try:
        client.show(cfg.vision.model)
    except Exception:
        log.warning(
            "Ollama model %s not found locally. Pull it with:\n  ollama pull %s\nSkipping vision step.",
            cfg.vision.model, cfg.vision.model,
        )
        return []

    sampled = frames[:: max(1, cfg.vision.every_nth_frame)]
    log.info("Vision-describing %d/%d frames via %s …", len(sampled), len(frames), cfg.vision.model)

    from tqdm import tqdm
    results: list[VisionResult] = []
    for f in tqdm(sampled, desc="Vision", unit="frame"):
        frame_path = video_out_dir / f.path
        if not frame_path.exists():
            continue
        try:
            img_b64 = base64.b64encode(frame_path.read_bytes()).decode("ascii")
            resp = client.generate(
                model=cfg.vision.model,
                prompt=cfg.vision.prompt.strip(),
                images=[img_b64],
                stream=False,
                options={"temperature": 0.2},
            )
            desc = (resp.get("response") or "").strip()
        except Exception as exc:  # noqa: BLE001
            log.warning("Vision call failed on frame %d: %s", f.index, exc)
            continue
        if desc:
            results.append(VisionResult(frame_index=f.index, timestamp=f.timestamp, description=desc))

    out_path.write_text(json.dumps([asdict(r) for r in results], ensure_ascii=False, indent=2),
                        encoding="utf-8")
    return results
