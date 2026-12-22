---
name: design-review
description: "Judge and fix a web page, app screen, poster or slide so it works and does not look generic: measured contrast, hierarchy, states, mobile, and a point of view. Use when reviewing a screenshot, staging site or design, when something looks off, amateur, templated or AI-made, before launch, or when choosing colours, type and layout for a new page."
metadata:
  version: 1.0.0
---

# Design Review

Turn "looks off" into a short list of defects, each with evidence and a fix. Look at the real thing at real size, on a phone width (390px) and a desktop width. If you cannot see it, say so; do not review code as if it were a picture.

## Review

1. **Job.** Who is this for, and what is the one thing they should do?
2. **First look.** Name the first three things your eye hit, before analysing. If the one thing is not among them, that is finding number one.
3. **Do the task.** Find the price, submit the form, trigger an error, use only the keyboard.
4. **Measure.** `python3 scripts/contrast.py "#99aaaa" "#ffffff"` prints the ratio and the nearest passing colour; `--css FILE` checks a stylesheet. Never state a ratio you did not compute.
5. **Look for what is missing:** empty, loading and error states; long names; zero results; a slow phone.

### Limits worth enforcing

| Check | Bar |
|---|---|
| Text contrast | 4.5:1; 3:1 for large text and control borders |
| Touch targets | 44px where possible; WCAG 2.2 AA sets 24px as the minimum |
| Reading width | 45 to 75 characters |
| Keyboard | every action reachable, focus always visible |
| Meaning | never by colour alone |
| Forms | visible label, error beside the field saying how to fix it |

### Severity

**Blocker:** the task fails or text cannot be read. **Major:** people hesitate, mistrust or misread. **Minor:** polish. **Taste:** a preference; label it as one. Also list what to **keep**, so a redesign does not destroy it.

```
Verdict: ship / fix blockers first / rethink, in one sentence
Eye path: 1st, 2nd, 3rd; should be ...
Findings: severity | where | evidence | fix
Keep: ...
Do first: the three fixes with the most effect for the effort
```

If three fixes give most of the value, do not recommend a redesign.

## Making something new

Decide three things in writing before drawing, or you will produce the average of everything:

1. **Feeling**, from the audience and subject. A dental clinic and a record label should not share a page.
2. **One idea from the subject's own world** that shapes the layout: a price list set like a menu, a logistics page built on a timetable.
3. **What you are giving up.** Restraint in everything except that idea.

Then: real words at real length, never filler. One text face plus at most one display face. Neutral colours and one accent that always means the same thing. Spacing from one scale, with some sections dense and some open.

**Signs of autopilot:** purple-to-blue gradient, three equal cards with icons, everything centred with rounded corners and a shadow, emoji as icons, a headline that would suit any company. Replace each with a decision; removing it is not enough.

**Swap test:** put a competitor's name on it. If nothing feels wrong, it has no identity yet.

Learn structure from other sites; never copy their assets or composition.
