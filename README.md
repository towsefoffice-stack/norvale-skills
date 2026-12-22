# Norvale Skills

![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)
![Skills](https://img.shields.io/badge/skills-9-brightgreen.svg)
![Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen.svg)

Skills that let Claude help run a real small business without losing track, inventing numbers or acting behind the owner's back.

Claude already does single business tasks well; [our own test](evals/README.md) found no gain from these skills there. What it does not have by itself is a set of records that lasts between sessions, limits that are checked by code, and a trail of who approved what. That is what this repo is for: small, tested scripts, with just enough text to use them.

**Free.** Python 3.9+ standard library only. No pip installs, API keys or paid services.

## Skills

| Skill | What it adds | Scripts |
|---|---|---|
| [business-os](skills/business-os/SKILL.md) | A business folder that remembers, approval gates, daily brief, ledger, invoices, pipeline, pricing, cash forecast | 11 |
| [market-research-engine](skills/market-research-engine/SKILL.md) | A claim ledger, freshness rules, and a check that the source page really says it | 4 |
| [marketing-os](skills/marketing-os/SKILL.md) | Offer and copy, test planning, honest A/B results, ad stop rules | 1 |
| [seo-audit-pro](skills/seo-audit-pro/SKILL.md) | A polite crawler that reports real faults by severity | 1 |
| [design-review](skills/design-review/SKILL.md) | Findings with evidence, measured contrast, a way out of generic layouts | 1 |
| [humanizer-plus](skills/humanizer-plus/SKILL.md) | Natural rewriting, plus proof that no fact changed | 1 |
| [token-saver](skills/token-saver/SKILL.md) | State files instead of history, and a packer for tools that cannot search | 1 |
| [grill-me-pro](skills/grill-me-pro/SKILL.md) | Questions a plan until its weak assumptions show, then records the decision | |
| [skill-forge](skills/skill-forge/SKILL.md) | Decide, write, validate and measure skills | 1 |

## A day with business-os

```console
$ python3 brief.py
Test Studio, 2027-01-12
  1 delivery  Acme: due 2027-01-11 (1d late). Next: send draft
  2 money     INV-0003 Birch Ltd owes USD 300.00, 10d late: second reminder, ask if anything is blocking payment
  3 decision  A-0007 waiting for the owner: Publish "Five booking mistakes"

$ python3 approval_check.py --action spend --amount 50 --currency USD
ASK: USD 50.00 already used in 30 days; cap is USD 80.00
```

Outside actions come back AUTO, ASK or NEVER. A new business starts with everything outside on ASK. An approval covers one exact action, its recipients, its amount and the contents of the file; change the draft and it must be asked again.

## Install

**Claude Code**, everything at once (skills, research server, approval hook):

```
/plugin marketplace add towsefoffice-stack/norvale-skills
/plugin install norvale-skills@norvale
```

Or copy single skills: `cp -r skills/humanizer-plus ~/.claude/skills/`. Copied this way, the hook and research server are not included.

**Claude app:** see the next section.

On Windows, replace `python3` with `python` in `hooks/hooks.json` and `.claude-plugin/plugin.json` if `python3` is not found. Until you do, the hook cannot run.

## Using it on the Free plan

You need no paid plan for the skills themselves. The one-command install and the approval hook need Claude Code, which the Free plan does not include.

1. In Claude, open **Settings > Capabilities** and turn on **Code execution and file creation**.
2. On this page press **Code > Download ZIP** and unzip it.
3. Open the `skills` folder and compress **one** skill folder, for example `humanizer-plus`. Windows: right-click, Compress to ZIP file. Mac: right-click, Compress.
4. In Claude, open **Customize > Skills**, upload that zip, and switch it on.
5. Start a new chat and ask normally: "Make this email sound like me."

Menu names can change; [Claude's help page](https://support.claude.com/en/articles/12512180-use-skills-in-claude) has the current ones.

| Skill | On the Free plan |
|---|---|
| humanizer-plus, grill-me-pro, marketing-os, design-review, token-saver, skill-forge | Works. Start with one or two |
| seo-audit-pro | Upload your site's HTML files. Crawling a live site may be blocked inside a chat |
| market-research-engine | Works with Claude's own web search. The script that opens source pages may be blocked |
| business-os | Works, but a new chat does not have your records. At the end of each chat ask for the `business` folder as a zip, and upload it at the start of the next. There is no hook, so read each request before saying yes |

Free usage is limited, and skills use some of it. Turn off the ones you are not using.

## Approval hook

Text in a skill can only ask an agent to behave. In Claude Code, the plugin also runs [gate_hook.py](skills/business-os/scripts/gate_hook.py) before each tool call. In a project with a business folder it asks you before recognised sending, publishing, paying and deleting, before an approval is recorded, and before your limits change. With a `STOP` file in the folder it refuses them. Elsewhere it does nothing.

It recognises tools and commands by name. It is a safety net, not a sandbox. Keep payment and publishing accounts on the least access that works.

## Research server

[norvale-research](mcp/README.md) gives any MCP client ten free tools: pages with their dates, page-change watching, search, suggestions, trends, country data, currency, domains, link checks, Wikipedia.

```bash
claude mcp add norvale-research -- python3 /path/to/norvale-skills/mcp/server.py
```

## What this does not do

- It does not connect your email, bank or shop. It works through tools you connect, or prepares things for you to send.
- It is not accounting, tax, legal or investment advice.
- The hash-chained logs show edits. They cannot stop someone with full access from rebuilding a whole file, so keep backups.
- It has not been shown to make Claude smarter. In a [small test](evals/README.md) of single tasks, Claude scored the same with and without the skills and used about a fifth more tokens with them. Long-running use has not been measured.

## Tests

```bash
python3 skills/skill-forge/scripts/validate.py skills
python3 -m unittest discover -s tests
python3 mcp/live_check.py        # calls the real services, so results vary
```

The first two need no internet.

## Contributing

A new skill must beat Claude without it on a real task. Bring the comparison. Original text only, no private data, scripts from the standard library, a test for every script.

## Support

Norvale Skills is free and stays free. If it saved you time, you can [support its development](https://towsef.gumroad.com/l/vakwnl) with any amount. Reporting a problem or sharing what worked helps just as much.

## License

[MIT](LICENSE) © Norvale Studio
