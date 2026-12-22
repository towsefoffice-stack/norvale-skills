# Reporting

## Daily

Start from `brief.py`, then write:

```
Done:      what was finished, with links, each one checked where it landed
Numbers:   from the scripts, with source
Problem:   what is stuck, since when, what would free it
Decide:    one proposed action, why, what waiting costs, approval id
Next:      tomorrow's first job
```

Bad news first when it matters. Leave out a line with nothing in it. Never report work as done because a tool said "success".

## Weekly

`brief.py --weekly`, then four sentences: are we on pace, what is the constraint now, what did we learn, what are the next three jobs. Copy the ledger head hash into the report: it proves later that the books were not rewritten.

## Monthly

- What brought in money, what cost money or time and returned nothing
- Lost reasons and refund reasons, most common first
- Which approvals were always a plain yes (propose a lane) and which lane caused a correction (propose closing it)
- One process to write down, one thing to stop doing

## Tests

Record before starting, in `experiments`: what changes, for whom, the one number, how long, and what result means keep. Judge with `marketing-os` `experiment.py` where it is installed. A test nobody would act on is not worth running.

## Running it on a schedule

If the host has scheduled tasks, this prompt works for a morning run:

> Use the business-os skill in <folder>. Run brief.py. Draft what is due. Take no outside action that is not AUTO. Send me the daily report with approval requests.

An unattended run never grants approvals. Requests wait for the owner.
