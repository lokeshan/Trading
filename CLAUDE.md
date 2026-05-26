# Trading Video Analysis Agent — project memory for Claude

This project turns Hindi trading-education videos into bilingual, timestamped
analysis you can later mine for trading rules.

## Two-stage workflow

1. **Extraction** (deterministic Python pipeline — `python -m trading_agent run`)
   - Extracts audio, transcribes Hindi, translates to English (faster-whisper)
   - Pulls keyframes (ffmpeg, interval + scene-change)
   - Runs OCR (Tesseract eng+hin)
   - Writes raw evidence: `output/<video>/REPORT.md` + `sections.json` + JSON artifacts

2. **Analysis** (you — when invoked via `claude` in this project)
   - Read the raw evidence the pipeline produced
   - Use your vision capability to inspect frames directly
   - Produce `output/<video>/ANALYSIS.md` with structured, actionable analysis

The user prefers this split because Stage 1 is mechanical (cheap, reproducible)
and Stage 2 is the part where intelligence is needed (concept extraction,
rule identification, contradiction-spotting).

## When the user says "analyze the videos" / "build the reports"

Run `/analyze-all` (analyzes every video in `output/`) or `/analyze <video_dir>`
for a specific one. Both slash commands live under `.claude/commands/`.

## Per-video output folder layout

```
output/<video_slug>/
  REPORT.md              # raw evidence — bilingual transcript chunked into sections, frames, OCR
  sections.json          # structured form of REPORT.md
  ANALYSIS.md            # ← YOU write this (the analytical report the user wants)
  audio.wav
  transcripts/
    hindi_segments.json  # word-level Hindi timing
    english_segments.json
    hindi.srt / english.srt
    hindi.txt / english.txt
  frames/
    interval/int_*.jpg
    scene/scene_*.jpg
    frames.json          # frame manifest: {index, timestamp, path, source}
  ocr.json               # per-frame OCR text
  vision.json            # only if LLaVA was enabled (usually absent — we use Claude vision instead)
```

## How to read these inputs efficiently

- **For the narrative** — start with `transcripts/english.txt` (translated) and
  `sections.json` (already chunked + has concept counts from `keywords.py`).
- **For timestamps** — `sections.json` has `start`/`end` per section;
  `transcripts/english_segments.json` has word-level.
- **For visuals** — open `frames/` images directly with the Read tool, focusing
  on frames cited in `sections.json` `frame_indices`. The OCR text in `ocr.json`
  is your fast skim — read the actual image only when you need to verify or
  describe a chart pattern.
- **For concept frequency** — `sections.json` `concepts` field already has
  mechanical counts (RSI, Support, Doji, Nifty, etc.). Use these as a spine;
  don't re-count by hand.

## Writing ANALYSIS.md — the structure the user wants

The user's downstream goal is building **trading logic** from these notes.
Optimize ANALYSIS.md for that: concrete rules, not vibes.

Required sections:

```markdown
# Analysis — <video name>

## Lesson summary
1-2 paragraphs. What is being taught at the highest level.
Mention the experience level (beginner / intermediate / advanced) and
the market (equity / F&O / index / crypto / etc.).

## Concepts taught
Ordered by appearance. For EACH concept:

### <Concept>
- **What the teacher says it is:** paraphrased definition (with English + Hindi original if vivid)
- **Discussed at:** `00:12:34 → 00:14:01` (link/reference to REPORT.md section)
- **Frames cited:** frame #42, #47 (embed the most informative)
- **Concrete example given:** what was shown / numbers used

## Rules and entry/exit criteria
ONLY include rules the teacher stated explicitly. No paraphrase that adds
information they didn't say. Format each rule as:

- **Setup:** `<conditions to be true>`
- **Entry:** `<specific trigger>`
- **Stop loss:** `<level / rule>`
- **Target:** `<level / rule>`
- **Source:** `<timestamp + section ref>`

If the teacher gives a rule conditionally ("only in trending markets"), capture
the condition. If they contradict themselves later, NOTE IT — don't pick one.

## Indicators / tools used
Bullet list with the settings if mentioned (RSI(14), EMA(20/50), etc.)

## Open questions & contradictions
Things that need clarification before you'd act on this material.

## Glossary (Hindi → English)
Any Hindi-specific trading terms the teacher used that are worth noting,
with a one-line explanation in English. (Tezi, Mandi, Bhaav, etc.)
```

## Style rules for ANALYSIS.md

- **Cite timestamps** for every claim — readers must be able to verify.
- **Embed only the most informative frames** — don't dump every frame.
- **Do not invent rules** the teacher didn't state. If you infer, mark it `(inferred)`.
- **Preserve Hindi originals** when the wording is specific or culturally loaded —
  e.g. don't translate "तेज़ी" away if it carries nuance.
- **No emojis** unless the user asks.

## Project commands the user already has

- `.\run.ps1 doctor` — verifies install
- `.\run.ps1 run` — runs the extraction pipeline
- `.\run.ps1 list` — shows which videos have been processed
- `.\run.ps1 clean -y` — wipes `output/`

When the user asks you to "process" or "extract" — they mean the Python pipeline.
When they ask you to "analyze" — they mean YOUR work, writing `ANALYSIS.md`.
