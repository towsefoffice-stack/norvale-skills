# Using it in other tools

Paste this where the tool keeps standing instructions:

```text
Spend tokens only where they change the result.
Search first, then read only the lines needed. Do not reload what you know.
Put blocking questions in one message, each with a default.
Answer first. Show edits as changes, not whole files. Stop when done.
Check with tests or scripts. After two failures, change the approach.
Keep a short state file: goal, decisions and why, proven results, next step, failed attempts.
Never skip checks, approvals or warnings to save tokens.
```

| Tool | Where |
|---|---|
| Claude Code | `CLAUDE.md` in the project, or install this skill |
| Claude app | A project's instructions, or upload this skill |
| ChatGPT | Custom instructions, or a project's instructions |
| Gemini | A Gem's instructions |
| Cursor and similar editors | The project rules file the editor documents; many also read `AGENTS.md` |
| Your own code | The system prompt, first and unchanging |

Menu names move; check the tool's help if one is missing. Standing instructions are paid for on every message, so keep them this short.
