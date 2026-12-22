---
name: skill-forge
description: "Create, repair and prove Agent Skills: decide whether a skill is worth having, write it, test that it triggers, and measure it against no skill. Use when turning a repeated task into a skill, when a skill misfires or adds nothing, when auditing a skill collection, or before publishing skills on GitHub."
metadata:
  version: 2.0.0
---

# Skill Forge

A skill earns its place only if the result is better with it than without it. Most are advice the model already follows.

## 1. Should it exist?

Run the task three times without a skill. Then write down what was wrong or missing. Build a skill only for gaps of these kinds:

| Gap | What goes in the skill |
|---|---|
| Facts the model cannot know | Your process, formats, names, limits |
| Work it does unreliably | A script: arithmetic, validation, state, comparison |
| Memory between sessions | A file format and scripts that read and write it |
| A rule that must hold | A check with an exit code, or a hook. Not a paragraph |
| A default you disagree with | A short, explicit instruction |

"Knows best practices for X" is not on the list. If the baseline was fine, stop.

## 2. Write it

- **Description:** what it does and when to use it, in words users type. 1,024 characters at most, and quoted if it contains a colon.
- **Body:** steps in order, the decision at each, what done looks like. Aim under 1,000 words; it is paid for every time the skill loads.
- **`references/`:** detail needed only sometimes, one topic per file, linked from the step that needs it.
- **`scripts/`:** say what success and failure look like in the output, use exit codes, and refuse bad input loudly.
- Keep every link inside the skill's folder, so it works when installed alone.
- For each sentence ask what would go wrong without it. Nothing: delete it.

## 3. Validate

```bash
python3 scripts/validate.py path/to/skills
```

Checks names, descriptions, links, script syntax, non-standard imports and leaked secrets. Then attack your own scripts: empty file, wrong type, negative number, not-a-number, missing file, two runs at once, text in another alphabet. A checker that passes empty input is worse than none.

## 4. Does it trigger?

Write 10 requests that should load it, including indirect ones, and 10 near misses that should not. Fresh session each. Fix the description, not the body, until at least 9 of 10 land on both sides. Test beside the other skills it will live with; two that claim the same words will fight.

## 5. Does it help?

Same tasks, same model, with and without. Judge blind against criteria written beforehand. Record wins, losses and token cost. No clear win: cut it or change it.

Report only what you ran. "Tests pass" needs tests in the repo; a percentage needs its method and its baseline next to it. Check the number can go down: if a nonsense input scores the same, it measures nothing.

## 6. Publish

README that says what each skill does and does not do, licence, changelog, tests that run on a clean copy. No private data in examples. Repeat step 5 when the model changes: a skill can turn from help into a handicap.
