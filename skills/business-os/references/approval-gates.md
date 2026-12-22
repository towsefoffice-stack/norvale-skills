# Approval gates

`policy.json` holds the owner's limits. `approval_check.py` applies them. When a rule and your judgement differ, the stricter one wins.

| Action name | Default | Can the owner loosen it? |
|---|---|---|
| `research` `draft` `produce` `quality_check` `update_records` `analyze` | AUTO | not needed |
| `publish` | ASK | yes, with a lane |
| `send_email` `send_dm` `outreach` | ASK | yes, with a lane and a recipient list |
| `spend` | ASK | yes, per item and per 30 days |
| `refund` | ASK | yes, per item and per 30 days |
| `discount` above `max_discount_percent` | NEVER | only by raising the maximum |
| `discount` within it, `price_change`, `contract`, `delete_data`, `cancel_service`, anything unlisted | ASK | no |
| Contacting anyone on the do-not-contact list | NEVER | no |
| `spam` `fabricate` `fake_engagement` `buy_reviews` `buy_followers` `share_personal_data` `enter_credentials` `evade_ban` | NEVER | no |

Name the action for what it is. Calling an ad payment `produce` to get AUTO is breaking the gate.

## policy.json

```json
{
  "currency": "USD",
  "spend_auto_limit": 20, "spend_auto_cap_30d": 60,
  "refund_auto_limit": 50, "refund_auto_cap_30d": 100,
  "max_discount_percent": 10,
  "followup_max": 2, "followup_min_days": 3,
  "lanes": [
    {"id": "blog-daily", "action": "publish", "max_per_day": 1, "expires": "2027-03-31"},
    {"id": "newsletter", "action": "send_email", "max_per_day": 200, "expires": "2027-02-28", "audience_file": "newsletter.txt"}
  ],
  "never_actions": [], "ask_actions": [], "stops": [], "hook_allow_tools": []
}
```

- A **lane** covers one kind of action, with a daily count and an end date. A lane for messages also needs a file listing every allowed recipient, one per line; each recipient counts toward the daily number.
- Limits apply only in the policy currency. Spending 50 three times is 150: the 30-day cap is what stops it.
- `stops` takes action names, lane ids or `all`. An empty file named `STOP` in the business folder stops everything outside at once.
- Missing or broken policy means everything is ASK.

## Asking well

One message, answerable with one word:

> **Publish** "Five booking mistakes" on the blog? It is attached, checked, and links work. Waiting costs nothing until Thursday. (A-0007)

For money, state amount, currency, who gets it, what for, and when you would stop.

## In Claude Code

The plugin's hook sits outside the agent. In a project with a business folder it prompts the owner before tools or commands that send, publish, pay or delete, before an approval is granted, and before `policy.json` changes. With `STOP` in place it refuses them.

It matches names, so an unusual tool or a script that sends from inside will pass unnoticed. To let a pre-approved lane run without the extra prompt, the owner adds that exact tool name to `hook_allow_tools`.

## Tell the owner now, not in the daily report

Security alerts, failed payments, platform warnings, legal threats, a mistake a client can see, money that does not add up, a deadline that will be missed, a log that fails its integrity check.
