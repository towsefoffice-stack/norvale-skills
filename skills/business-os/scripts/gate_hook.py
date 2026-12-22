#!/usr/bin/env python3
"""Claude Code PreToolUse hook: puts the owner in front of outside actions.

The skill text asks the agent to respect the gates. This hook does not rely on
that: Claude Code runs it before every tool call, and it answers "ask" (the
owner sees a prompt) or "deny".

  deny  outside actions while a STOP file exists; hand edits to the hash-chained logs
  ask   sending, publishing, paying, deleting; granting an approval; changing
        policy.json, the do-not-contact list or STOP

It stays silent unless a business folder is found ($BOS_DIR, or policy.json
next to business-state.json in ./ or ./business, here or in a parent folder).
It recognises tools and commands by name. It is a safety net, not a sandbox:
a script that sends mail from inside Python will not be recognised.
Tools listed in policy.json "hook_allow_tools" are left to normal permissions.
"""
import json
import os
import re
import sys
from pathlib import Path

LOGS = ("ledger.jsonl", "approvals.jsonl", "gate_log.jsonl")
OWNER_FILES = ("policy.json", "do_not_contact.json", "STOP")
# Matched against whole words of an MCP tool name, e.g. mcp__mail__send_message.
OUTSIDE = {"send", "reply", "forward", "publish", "post", "tweet", "pay", "charge", "refund", "purchase", "buy",
           "checkout", "order", "subscribe", "transfer", "payout", "delete", "remove", "trash", "cancel", "invite",
           "share", "launch", "schedule", "broadcast", "email", "sms", "call", "deploy", "submit"}
READS = {"get", "list", "search", "read", "fetch", "find", "query", "draft", "drafts", "preview", "count", "describe"}
COMMANDS = re.compile(
    r"\bcurl\b[^|;&]*(\s-X\s*['\"]?(POST|PUT|PATCH|DELETE)|\s--request[ =]['\"]?(POST|PUT|PATCH|DELETE)|\s(-d|--data\S*|-F|--form\S*|--json|-T|--upload-file)\b)"
    r"|\bwget\b[^|;&]*--(post|method|body)"
    r"|(^|[;&|(\s])(sendmail|mailx?|mutt|msmtp|swaks)\s"
    r"|\bgit\s+(-\S+\s+)*push\b|\bgh\s+(pr|issue|release|repo|gist|workflow|api)\s+(create|comment|edit|delete|merge|close|run|-X|--method)"
    r"|\b(npm|pnpm|yarn)\s+publish\b|\btwine\s+upload\b|\b(vercel|netlify|wrangler|firebase|surge|flyctl|fly)\s+\S*\s*(deploy|publish|--prod)"
    r"|\b(vercel|netlify)\b[^|;&]*--prod\b|\b(vercel|surge)\s*($|[;&|])|\bfirebase\s+deploy\b|\bwrangler\s+(deploy|publish)\b",
    re.I | re.M)
WRITES = re.compile(r">|\b(rm|mv|cp|tee|sed\s+-i|truncate|dd|ln|chmod|unlink|touch|python3?|perl|node)\b")


def find_business(cwd):
    explicit = os.environ.get("BOS_DIR")
    if explicit:
        root = Path(cwd, explicit)
        return root if root.is_dir() else None
    here = Path(cwd or ".").resolve()
    for folder in (here, *here.parents):
        for root in (folder, folder / "business"):
            if (root / "policy.json").is_file() and (root / "business-state.json").is_file():
                return root
    return None


def words(name):
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name)
    return [w for w in re.split(r"[^a-z0-9]+", spaced.lower()) if w]


def judge(tool, tool_input, root):
    """Return (decision, reason) or None for no opinion."""
    stopped = (root / "STOP").exists()

    def outside(what):
        if stopped:
            return "deny", f"The owner's STOP file is in place, so {what} is blocked."
        return "ask", f"Business OS: {what}. Has the owner approved exactly this?"

    if tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        path = Path(str(tool_input.get("file_path") or tool_input.get("notebook_path") or ""))
        try:
            inside = path.is_absolute() and path.resolve().parent == root.resolve() or not path.is_absolute()
        except OSError:
            inside = True
        if inside and path.name in LOGS:
            return "deny", f"{path.name} is append-only. Use the script; corrections are new entries."
        if inside and path.name in OWNER_FILES:
            return "ask", f"This changes {path.name}, which sets what the agent may do. Only the owner decides that."
        return None
    if tool in ("Bash", "PowerShell", "Monitor"):
        command = str(tool_input.get("command") or "")
        if re.search(r"approvals\.py\b", command) and re.search(r"\bgrant\b", command):
            return "ask", "This records YOUR approval. Say yes only if you agreed to this exact action."
        own_script = re.fullmatch(r"\s*(cd\s+\S+\s*&&\s*)?python3?\s+\S*(approval_check|approvals|ledger|invoices|pipeline|pricing"
                                  r"|cashflow|brief|validate_state|init_business)\.py\b[^;&|<>`$\n\r]*", command)
        if own_script:
            return None
        for name in LOGS + OWNER_FILES:
            if re.search(rf"(^|[\s/'\"=>]){re.escape(name)}\b", command) and WRITES.search(command):
                return "ask", f"This command may change {name} directly instead of through its script."
        if COMMANDS.search(command):
            return outside("this command sends or publishes something")
        return None
    if tool.startswith("mcp__"):
        try:
            allowed = json.loads((root / "policy.json").read_text(encoding="utf-8")).get("hook_allow_tools", [])
        except (ValueError, OSError, AttributeError):
            allowed = []
        parts = words(tool.split("__")[-1])
        if parts and parts[0] in READS:
            return None
        hit = next((w for w in parts if w in OUTSIDE), None)
        if not hit or (tool in allowed and not stopped):
            return None
        return outside(f"{tool.split('__')[-1]} acts outside this workspace")
    return None


def main():
    try:
        event = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        root = find_business(event.get("cwd") or os.getcwd())
        verdict = judge(event.get("tool_name", ""), event.get("tool_input") or {}, root) if root else None
    except Exception as exc:  # a broken check must not wave things through
        verdict = "ask", f"Business OS gate could not check this call ({exc})."
    if verdict:
        json.dump({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": verdict[0],
                                          "permissionDecisionReason": verdict[1]}}, sys.stdout)
    return 0


if __name__ == "__main__":
    sys.exit(main())
