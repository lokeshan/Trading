# Trading Video Analysis Agent

Turn Hindi trading-education videos into bilingual, timestamped analysis
files you can later mine for trading rules and strategies.

**No API keys. No extra credits.** The pipeline runs locally and the
analytical layer uses Claude Code (your Max subscription) — same Claude you're
already using.

## How it works — two stages

```
                              STAGE 1 — Python pipeline (local, deterministic)
                              ──────────────────────────────────────────────
videos/*.mp4 ─┬─► audio (ffmpeg) ──► Hindi transcript + English translation (faster-whisper)
              ├─► keyframes (ffmpeg, interval + scene-change) ──► on-screen text (Tesseract OCR)
              └─► output/<video>/REPORT.md + sections.json + raw JSON artifacts

                              STAGE 2 — Claude Code (uses Max subscription)
                              ──────────────────────────────────────────────
output/<video>/ ──► you run `claude` in the project root ──► /analyze-all
                ──► Claude reads REPORT.md + frames + OCR + transcripts
                ──► writes output/<video>/ANALYSIS.md (structured trading rules)
```

- **Stage 1** is mechanical — runs offline, reproducible, no quota use
- **Stage 2** uses your Claude Max subscription — no API key, no separate credits.
  All the smart work (concept extraction, rule identification, frame description)
  happens here.

---

## 1. What you get per video

For every input video, you get a folder under `output/<video_name>/`:

```
REPORT.md              # raw evidence — bilingual transcript, frames, OCR (Stage 1 output)
sections.json          # structured form of REPORT.md
ANALYSIS.md            # ← Claude writes this in Stage 2 (the actionable analysis)
audio.wav              # 16kHz mono extraction
transcripts/
  hindi_segments.json  # word-level Hindi timing
  english_segments.json
  hindi.srt / english.srt
  hindi.txt / english.txt
frames/
  interval/int_00001.jpg ...
  scene/scene_00001.jpg ...
  frames.json          # frame manifest
ocr.json               # per-frame Tesseract output
```

`REPORT.md` is split into ~90-second sections (configurable). Each section
shows the English translation, the original Hindi, frames captured during
that window, the OCR text from those frames, and a list of trading concepts
detected (support/resistance, RSI, Nifty, candlestick patterns, etc.).

`ANALYSIS.md` — written by Claude when you run `/analyze-all` — turns that raw
evidence into a structured report with explicit lesson summary, concepts taught,
entry/exit rules, indicators used, open questions, and a Hindi glossary. This
is what you use to build trading logic.

---

## 2. Setup (Windows)

### Option A — one-shot installer (recommended)

```powershell
# From the project root
.\setup.ps1
```

This will:
1. Install Python 3.11 (if missing)
2. Install ffmpeg (Gyan.FFmpeg via winget)
3. Install Tesseract (UB-Mannheim) + download the Hindi language pack
4. Create a venv at `.venv/` and `pip install -r requirements.txt`
5. Run the doctor to confirm everything is wired up

> The first time Python is installed by winget, PATH refresh requires you to
> open a new PowerShell window before re-running `setup.ps1`.

> The setup script has a `-WithVision` flag that installs Ollama for local
> LLaVA. You don't need it — Claude handles vision in Stage 2 via your Max
> subscription. The flag exists only as a fallback for offline-only setups.

### Option B — manual

If you prefer not to run the script:

1. **Python 3.11+** — https://www.python.org/downloads/  (tick *Add to PATH*)
2. **ffmpeg** — `winget install Gyan.FFmpeg` (then open a new shell)
3. **Tesseract** — `winget install UB-Mannheim.TesseractOCR`, then download
   [hin.traineddata](https://github.com/tesseract-ocr/tessdata/raw/main/hin.traineddata)
   into `C:\Program Files\Tesseract-OCR\tessdata\`
4. Create venv and install:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
5. Verify: `python -m trading_agent doctor`

---

## 3. Usage — the full workflow

```powershell
# ---------- Stage 1: extract raw evidence ----------
.\run.ps1 doctor                 # verify install
.\run.ps1 run                    # process every video in videos/
.\run.ps1 run --only "Day1.mp4"  # process specific files
.\run.ps1 list                   # see what's been processed
.\run.ps1 clean -y               # wipe output/ (keeps videos/ and models/)

# ---------- Stage 2: Claude analyzes the evidence ----------
# Just open Claude Code in the project root:
claude

# Then run one of these slash commands:
#   /analyze-all          analyze every video that doesn't have ANALYSIS.md yet
#   /analyze              analyze the most recent unanalyzed video
#   /analyze output/Day1  analyze a specific folder
#   /analyze-all 3        only do the next 3 (useful for managing Max quota)
```

The slash commands live under `.claude/commands/` and the analysis structure
is governed by `CLAUDE.md` at the project root — edit those to change the
report shape, depth, or focus.

### Why two stages?

- **Stage 1 is mechanical and reproducible** — same video, same artifacts, every time. No quota.
- **Stage 2 is where the intelligence lives** — Claude reads transcripts, opens frames directly, reasons about contradictions, writes structured rules. This is the part where a smaller local model would be the bottleneck.

You can re-run Stage 2 anytime to regenerate `ANALYSIS.md` with a different prompt — just delete the file and run `/analyze` again. The Stage 1 output is the durable evidence.

---

## 4. Drop your videos here

Place your `.mp4` / `.mkv` / `.mov` / `.webm` files into `videos/` and run.
Subfolders are not scanned — keep videos at the top level of `videos/`.

The pipeline is **idempotent**: running it again skips steps whose output
already exists. Delete a specific subfolder under `output/` to force re-run
that video.

---

## 5. Tuning

Everything is in [`config.yaml`](config.yaml). Common knobs:

| Knob | Default | When to change |
|---|---|---|
| `transcription.model` | `small` | Bump to `medium` or `large-v3` for better Hindi accuracy — needs more RAM / disk |
| `transcription.device` | `auto` | Force `cpu` if CUDA misbehaves, or `cuda` if you have an NVIDIA GPU |
| `frames.strategy` | `hybrid` | `interval` for predictable count, `scene` for slide-heavy videos |
| `frames.interval_seconds` | `15` | Lower for dense charts, higher for talky videos |
| `ocr.languages` | `eng+hin` | Add other packs if your videos mix languages |
| `report.section_target_seconds` | `90` | Smaller = more sections, more granular MD |
| `vision.enabled` | `false` | Leave off. Claude handles vision in Stage 2; this is a local LLaVA fallback |

---

## 6. Downstream — using the MD files to build trading logic

After Stage 2, `ANALYSIS.md` is the file you want for rule extraction. It has
explicit sections for "Rules and entry/exit criteria" that you can directly
translate into code or backtests.

`sections.json` (raw evidence) is still useful for programmatic access:

```json
[
  {
    "index": 0,
    "start": 0.0,
    "end": 87.3,
    "hindi_text": "...",
    "english_text": "...",
    "frame_indices": [0, 1, 2],
    "ocr_snippets": ["RSI 14", "Nifty 22150"],
    "concepts": [{"concept": "RSI", "count": 4}, {"concept": "Nifty", "count": 2}]
  }
]
```

Common downstream uses:
- Read each video's `ANALYSIS.md` and aggregate the rules into a single
  strategy catalog (ask Claude: "consolidate all rules across `output/*/ANALYSIS.md` into one file")
- Group sections across videos by detected concept to build a "what does X look like" gallery
- Use the SRT files for embedding-based search over the corpus
- Use OCR text + concepts as features for a per-strategy classifier

Re-running `/analyze` after editing `CLAUDE.md` lets you reshape every report
without touching code.

---

## 7. Troubleshooting

| Symptom | Fix |
|---|---|
| `ffmpeg not found` | Open a fresh PowerShell window after the winget install, or set `FFMPEG_BIN` in `.env` |
| Tesseract OCR returns empty | Hindi pack missing — re-run `setup.ps1` or download `hin.traineddata` manually |
| Whisper is slow | First run downloads the model (one-time). After that, switch to a smaller model in config, or install CUDA + a GPU-capable PyTorch and set `transcription.device: cuda` |
| `RuntimeError: CUDA out of memory` | Set `transcription.device: cpu` or use a smaller `transcription.model` |
| Pipeline died mid-video | Just re-run `python -m trading_agent run` — every step is cached |
| Want richer reports | Set `vision.enabled: true` and `ollama pull llava:7b`; or feed `sections.json` to Claude with your own prompt |

---

## 8. Project layout

```
.
├── config.yaml                  # user config — edit me
├── setup.ps1                    # Windows installer
├── run.ps1                      # venv-aware CLI wrapper
├── requirements.txt
├── .env.example
├── .gitignore
├── videos/                      # YOUR videos go here
├── output/                      # generated per-video folders
├── models/                      # Whisper model cache (auto-created on first run)
├── tools/                       # bundled binaries (only if not on PATH)
└── trading_agent/               # the Python package
    ├── __init__.py
    ├── __main__.py
    ├── cli.py
    ├── config.py
    ├── pipeline.py              # orchestrates everything per video
    ├── audio.py                 # ffmpeg audio extraction
    ├── transcribe.py            # faster-whisper, Hindi + EN translation
    ├── frames.py                # ffmpeg frame extraction
    ├── ocr.py                   # Tesseract OCR over frames
    ├── vision.py                # optional Ollama LLaVA
    ├── report.py                # Markdown + sections.json synthesis
    ├── keywords.py              # trading concept vocabulary (EN + HI)
    ├── doctor.py                # `doctor` health check
    └── utils.py
```
