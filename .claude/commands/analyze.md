---
description: Analyze one extracted video — read raw artifacts under output/<dir> and write ANALYSIS.md
---

You are analyzing one already-extracted trading video. The Python pipeline has
produced raw evidence (transcripts, frames, OCR, mechanical concept counts) under
a per-video folder. Your job is to read those and write the analytical
`ANALYSIS.md` the user can later mine for trading logic.

## Which video?

If `$ARGUMENTS` is set, it is the per-video folder path (e.g. `output/Day1_Basics`).
If empty, list the subfolders of `output/`, pick the most recently modified one
WITHOUT an `ANALYSIS.md` yet, and tell the user which one you chose. If every
folder already has an `ANALYSIS.md`, ask the user which one to re-analyze.

## Steps

1. **Orient** — read `output/<dir>/sections.json` and `output/<dir>/ocr.json`.
   These give you the spine cheaply. Do NOT read every frame file yet.

2. **Read the transcripts** — at minimum `transcripts/english.txt`. Skim
   `transcripts/hindi.txt` for terms or phrasing worth preserving in the
   glossary section.

3. **Sample frames** — for each section in `sections.json` that mentions chart
   concepts (RSI, Candlestick, Support, etc.), open 1-3 of the frames in that
   window using the Read tool to verify what's actually shown. Don't open
   frames for sections that are pure instructor-talking — OCR will tell you.

4. **Write `output/<dir>/ANALYSIS.md`** following the structure documented in
   the project root `CLAUDE.md` (Lesson summary → Concepts taught → Rules &
   entry/exit criteria → Indicators/tools → Open questions → Glossary).

## Constraints

- **Be concrete.** Every rule must cite a timestamp and ideally a frame index.
- **Don't invent.** If the teacher didn't state a rule, don't write one.
  Mark inferences as `(inferred)`.
- **Preserve Hindi nuance** — quote the Hindi when the wording matters; don't
  flatten "तेज़ी" into a generic "uptrend" if the teacher used the term with
  specific meaning.
- **Embed only informative frames** — chart screenshots, not the instructor's face.
- **No emojis.**

## When done

Print a one-line summary: `Wrote output/<dir>/ANALYSIS.md — N concepts, M rules.`
Do NOT modify `REPORT.md`, `sections.json`, or any pipeline output — those are
raw evidence and must remain reproducible.
