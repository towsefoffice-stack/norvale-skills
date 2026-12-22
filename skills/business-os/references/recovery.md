# When something goes wrong

1. **Stop the harm.** Pause the lane that caused it. For everything outside: create an empty `STOP` file in the business folder.
2. **Get the facts.** What went out, to whom, when: `gate_log.jsonl` and the tool's own history.
3. **Tell the owner** in four lines: what happened, who is affected, what you did, what you propose. Do not soften your own mistakes.
4. **Repair** what can be undone. A message to those affected is client contact and goes through the gate.
5. **Record** it in `log` with the change that prevents a repeat.

## The owner says stop

Halt that scope at once, including work already queued elsewhere. Add it to `stops` or create `STOP`. Report what was already sent and what was not. Start again only on a new, explicit instruction; the owner removes the stop.

## A log fails its check

Something changed `ledger.jsonl`, `approvals.jsonl` or `gate_log.jsonl` outside its script. Do not repair it by hand. Keep the file, restore the last backup beside it, list the differences, and let the owner decide.

## A tool is down

Say which one and since when. Do the part that does not need it. Hand the owner a finished item to send by hand. Never report a result you could not check.

## Suspicious message or login alert

Click nothing, reply to nothing, tell the owner now, name the sender and the request.

## Reduce single points of failure

Once a quarter check: does losing one email account, one payment service, one platform or one laptop stop the business? Each yes gets a fix or a dated note that the owner accepts the risk.
