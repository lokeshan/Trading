---
description: Analyze every extracted video under output/ that doesn't yet have an ANALYSIS.md
---

Run the same analysis as `/analyze` over every subfolder of `output/` that
does not yet have an `ANALYSIS.md` file. Process them one at a time, in the
order they were modified (oldest first).

## Steps

1. List `output/` and find subfolders that contain `sections.json` but no
   `ANALYSIS.md`. If there are none, tell the user "All videos already
   analyzed — pass a specific folder to /analyze to redo one."

2. For each such folder, follow the full `/analyze` workflow (see the
   `/analyze` command and project `CLAUDE.md` for the structure of ANALYSIS.md).

3. After each video, print a one-line progress: `[i/N] <folder> — done`.

4. At the end, summarize: total videos analyzed, total concepts identified
   across all of them (sum from the concept counts), and any videos where the
   raw evidence looked too thin to write a confident analysis (note them so
   the user can re-extract with a better Whisper model).

## Constraints

Same as `/analyze`. Be concrete, cite timestamps, don't invent rules, preserve
Hindi nuance when it carries meaning.

## Quota mindfulness

This command can be heavy if there are many long videos. If `$ARGUMENTS` is
set to a number (e.g. `/analyze-all 3`), process at most that many videos
this run, save what you wrote, and tell the user how many remain.
