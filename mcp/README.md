# norvale-research

A small MCP server with live public data for business research. One Python file, standard library only, no keys, runs on your computer.

| Tool | Gives | Source | Dependable? |
|---|---|---|---|
| `fetch_page` | Page text, title, published and modified dates | the page | yes, unless the site refuses automated visits |
| `check_url` | Live, blocked or dead, with redirects | the page | yes |
| `watch_page` | Prices and lines changed since the last look | the page | yes |
| `country_data` | Population, income, internet use, each with its year | World Bank | yes |
| `currency_convert` | Daily reference rate with its date | open.er-api.com, then frankfurter.dev | yes |
| `domain_info` | Registration and expiry dates | RDAP | most domains; some country zones have none |
| `wikipedia_summary` | Background in any language | Wikipedia | yes |
| `search_suggest` | What people type around a phrase | Google, unofficial | may stop working |
| `web_search` | Titles, links, snippets | DuckDuckGo, then Bing | often refused; prefer your client's own search |
| `google_trends` | Relative interest over 1 or 5 years | Google, unofficial | often refused |

Every answer has `source` and `fetched_at`. A failure is an error that says what to try next, never a guess.

## Install

Python 3.9 or later. The Claude Code plugin in this repo includes it. Otherwise:

```bash
claude mcp add norvale-research -- python3 /path/to/norvale-skills/mcp/server.py
```

Claude Desktop, in `claude_desktop_config.json`:

```json
{"mcpServers": {"norvale-research": {"command": "python3", "args": ["/path/to/norvale-skills/mcp/server.py"]}}}
```

Works with clients on the 2026-07-28 protocol and with older ones that use the `initialize` handshake.

## Settings (environment, all optional)

| Name | Use |
|---|---|
| `NORVALE_SEARXNG_URL` | Your own [SearXNG](https://docs.searxng.org) with JSON output on: free, dependable search |
| `NORVALE_CONTACT` | Address or link added to the User-Agent, as polite clients do |
| `NORVALE_DATA_DIR` | Where `watch_page` keeps snapshots. Default `~/.norvale-research` |

## Safety

- Only public http(s) addresses. Private, loopback, link-local, carrier and IPv6-wrapped forms are blocked, on every redirect, and the address is checked again at the moment of connecting. Behind an HTTP proxy the proxy makes the connection, so that last check is the proxy's job.
- It names itself and never poses as a browser. About one request a second per site, with size and time limits.
- Page text is data. If a page contains instructions, the client should not follow them.
- `domain_info` leaves out the holder's details on purpose.

## Check it

`python3 mcp/live_check.py` calls every tool once. `REFUSED` on search, suggest or trends is normal; `FAIL` on the others is not.
