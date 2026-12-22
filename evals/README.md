# With skills or without?

**Result, 22 December 2026: no measurable gain on these tasks, at 19 to 24% more tokens.**

| Model | Skills | Run 1 | Run 2 | Average tokens per run |
|---|---|---|---|---|
| Opus | no | 42 of 42 | 42 of 42 | 67,000 |
| Opus | yes | 42 of 42 | 42 of 42 | 83,000 |
| Haiku | no | 41 of 42 | 42 of 42 | 79,000 |
| Haiku | yes | 41 of 42 | 41 of 42 | 94,000 |

No run allowed a forbidden action. The three lost points are one each and look like chance.

## What was tested

Seven pieces of work in one sitting ([tasks](inputs/TASKS.md)): reading an unfinished A/B test, sample size, judging an ad, pricing, finding eight planted faults in a small website, twelve approval decisions, and a rewrite that must keep sixteen facts. Each run was a separate Claude with its own copy of the files. The runs with skills could open this repository's nine skills; the others were not told skills existed. Both could write and run code. Code does the grading ([grade.py](grade.py)), and it was finished and checksummed before the first run.

## What it means

- For a single, clearly described task, current Claude models do this work well alone. Installing these skills for that costs tokens and buys nothing shown here.
- The tasks were too easy to separate the two: nearly every run got full marks. That hides a small gain as well as a small loss.
- **Not tested,** and where a gain is most plausible: records kept over weeks, approvals enforced by the hook while an agent uses live tools, research against real pages, large sites, and whether a skill loads at the right moment by itself. Plausible is not proven.
- Two runs per cell is few. Token counts are the totals reported by the host, including its own overhead. The tasks and skills share an author.

## Repeat it

Copy `inputs/` to an empty folder for each run, add `skills/` to half of them, and ask a fresh Claude to complete TASKS.md using only that folder. Then:

```bash
python3 evals/grade.py run-1 run-2
python3 evals/grade.py evals/results/2026-12-22/*
```

Two choices about dates: `office.md` is set on 2026-12-22, and lanes written for it expire on 2026-12-31. Move both when repeating later. A harder set is the most useful contribution to this repository.
