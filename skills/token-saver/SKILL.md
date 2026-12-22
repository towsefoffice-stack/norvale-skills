---
name: token-saver
description: "Finish long or costly AI projects with less context: a short state file that replaces re-pasted history, reading only the passages that matter, and a script that packs relevant excerpts for chat tools that cannot search files. Works with Claude, ChatGPT, Gemini, Cursor and others. Use when hitting context, usage or cost limits, when a project spans many sessions or tools, or when setting up instructions for an AI tool."
metadata:
  version: 3.0.0
---

# Token Saver

Spend tokens where they change the result. The three big leaks are history carried along after it stopped mattering, files read whole for one fact, and work redone because the request was unclear.

## 1. Replace history with a state file

At each milestone, and before a session ends, write what the next session needs. Then start fresh from the file instead of continuing a long thread. Format: [state-template](references/state-template.md).

Keep decisions with their reason, results already proven, the next step, and what was tried and failed. Leave out how you got there. If a fact is needed later and is not in the file, the file was too short; add it.

## 2. Read the passage, not the file

- Can search files (Claude Code, Cursor, most agents): search for the exact term, read the lines around it, widen if needed. Read a whole file only when its structure is the question, or it is short.
- Cannot search (a chat window, a plain API call): pack the passages.

```bash
python3 scripts/context_pack.py ./project --query "refund limit approval" --budget 4000 --out pack.md
```

It ranks passages by how rare the matching words are, keeps file names and line numbers, skips secret files and masks secret-looking values. Look through the pack before pasting it into someone else's service. If it reports words "not found anywhere", try the project's own wording. How well it works, and how that was measured: [benchmark](references/benchmark.md).

Filter logs and tables with a script and bring back the few lines that matter.

## 3. Ask once, build once

- Before starting: goal, limits, format, what done looks like. Put blocking questions in one message, each with a default.
- Large or visual work: one sample, a yes, then the rest.
- Check with a test or script, not by asking a model to read its own work again.
- After two failures with the same approach, change the approach. Say what failed.

## 4. Write less

Answer first. Edits as changes, not whole files. Do not repeat what is already on screen. Stop when done is reached.

## 5. Use the smallest model that passes

Counting, converting and checking go to a script. Sorting, extracting and reformatting go to a small model. Judgement, hard bugs and anything a customer sees go to a strong one. Escalate the piece that failed, not the whole job.

## 6. Repeated calls through an API

Providers charge less for a repeated beginning of a prompt, if it is identical to the character. Put fixed instructions and reference first, changing material last, and keep dates and ids out of the fixed part. Look up current minimum sizes, lifetimes and prices in the provider's documentation.

## Never save on

Checking facts that will be acted on, approvals and safety checks, warnings, or anything the user asked to see. A wrong answer is the most expensive one.

To use these habits in another tool, paste the snippet in [adapters](references/adapters.md).
