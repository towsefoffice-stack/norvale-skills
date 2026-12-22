---
name: humanizer-plus
description: "Rewrite stiff, inflated or AI-sounding text so it reads like a person wrote it, with a script that proves no fact, number, name or quote was lost or invented. Use for articles, emails, landing pages, reports or posts that sound generic or machine-made, when asked to humanize, tighten, or match someone's voice, or to check an edit against its original."
metadata:
  version: 2.0.0
---

# Humanizer Plus

Machine prose is easy to spot because it avoids committing: it inflates, hedges, balances and repeats one rhythm. Swapping words does not fix that. Saying something specific does.

## Steps

1. **Voice.** Ask for or find two samples the author wrote. Note sentence length, formality, favourite words, words they would never use. A sample outranks every rule below.
2. **Save the original** to a file.
3. **Find the point** of each paragraph. No point: cut it.
4. **Rewrite whole paragraphs**, not words. Say the thing, then the detail that proves it. Vary length because the thought does.
5. **Prove it:** `python3 scripts/check_edit.py before.txt after.txt`. Explain or fix every LOST and ADDED line.
6. Read it once as the recipient. Would they know who wrote it and what to do?

## What to look for

| Tell | Instead |
|---|---|
| "plays a crucial role in", "a testament to" | the fact and its size |
| "It's not just a tool, it's a mindset" | what it is |
| "Studies show", "experts agree" | the study, or cut the claim |
| Three adjectives in a row | the one that is true |
| Every paragraph opens with However, Additionally | nothing; the order carries it |
| A bold label on every bullet, headings over short text | prose |
| A last paragraph that repeats the first | stop earlier |
| Hedge on hedge: "may potentially help" | one honest hedge, or none |

One tell is not a crime. Good writers use dashes and lists of three. Fix clusters.

> **Before:** In today's fast-paced digital landscape, leveraging robust tools is crucial for businesses looking to streamline operations.
> **After:** Pick one place to keep customer records, and copy from it. Most of the wasted hours are in the copying.

## Limits

- Invent nothing: no anecdote, opinion, figure or quote the author did not give. Where one would help, leave `[your example here]`.
- Keep legal, medical and technical terms exact, and keep warnings complete.
- For another language, follow how people write in that language, not a translation of these rules. In Bangla, for example, mixing formal and spoken forms in one text is a common giveaway.
- Fake slang is worse than stiffness.
- Do not promise a result on any AI detector; they are unreliable, and this does not aim at them. If the text is for a course that forbids AI help, say so instead of disguising it.
