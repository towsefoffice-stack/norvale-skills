# State file

Aim for under 500 tokens. `context_pack.py --estimate STATE.md` gives a rough count.

```markdown
# State: <project>, <date>
Goal: <one line, with what done looks like>
Proven: <result> (checked by <test, link, file>)
In progress: <what, where it stands>
Next: <one action>
Decisions:
- <choice>, because <reason>. Reopen if <condition>
Tried, failed: <what>, <why>
Waiting on: <who, for what>
Limits: <budget, approvals, formats>
Where things are: <paths and links, not contents>
```

Write it so a stranger could continue. Separate *proven* from *believed*: the next session will trust every line. When it outgrows one screen, move finished phases to an archive file and leave a link.

## Handing over

> Continue <project>. Read STATE.md first. Do only the Next item. Check it with <test>. Update STATE.md before you finish.
