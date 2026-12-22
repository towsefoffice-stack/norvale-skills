#!/usr/bin/env python3
"""Check every skill in a folder before release. Stdlib only.

  validate.py [skills_dir]

Errors: bad name or description, broken links, links that leave the skill's
own folder (they break when one skill is installed alone), scripts that do not
compile or (on Python 3.10+) import something outside the stdlib, likely secrets, stray files.
Warnings: a SKILL.md long enough to be a cost every time it loads.
"""
import ast
import re
import sys
from pathlib import Path

SECRET = re.compile(r"sk_live_\w{8,}|sk-ant-[\w-]{20,}|AKIA[0-9A-Z]{16}|gh[pousr]_\w{30,}|-----BEGIN [A-Z ]*PRIVATE KEY")
LINK = re.compile(r"\]\((?!https?://|mailto:|#)([^)\s]+)\)")
STDLIB = getattr(sys, "stdlib_module_names", None)  # Python 3.10+


def check(folder):
    errors, warnings = [], []
    main = folder / "SKILL.md"
    if not main.is_file():
        return [f"{folder.name}: no SKILL.md"], warnings
    text = main.read_text(encoding="utf-8")
    front = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not front:
        return [f"{folder.name}: no frontmatter"], warnings
    fields = dict(re.findall(r"^(name|description):\s*(.+?)\s*$", front[1], re.M))
    name, desc = fields.get("name", ""), fields.get("description", "").strip("\"'")
    if name != folder.name or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name) or len(name) > 64:
        errors.append(f"{folder.name}: name must match the folder, lowercase-with-hyphens, up to 64 characters")
    if not 40 <= len(desc) <= 1024:
        errors.append(f"{folder.name}: description is {len(desc)} characters; needs 40-1024")
    if re.search(r"[<>]", desc):
        errors.append(f"{folder.name}: description cannot contain angle brackets")
    if ": " in desc and not re.match(r"[\"']", fields.get("description", "")):
        errors.append(f"{folder.name}: description has ': ' and must be quoted to be valid YAML")
    if not re.search(r"\buse (when|for|whenever|before|after)\b", desc, re.I):
        warnings.append(f"{folder.name}: description never says when to use the skill")
    words = len(text.split())
    if words > 2000:
        warnings.append(f"{folder.name}: SKILL.md is {words} words; move detail to references/")
    for path in sorted(p for p in folder.rglob("*") if p.is_file()):
        where = path.relative_to(folder.parent).as_posix()
        if "__pycache__" in path.parts or path.suffix == ".pyc":
            continue  # made by running the scripts; .gitignore keeps it out
        if path.name in (".DS_Store", "Thumbs.db"):
            errors.append(f"{where}: delete before release")
            continue
        try:
            body = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if SECRET.search(body):
            errors.append(f"{where}: contains something that looks like a secret")
        if path.suffix == ".md":
            for link in LINK.findall(re.sub(r"```.*?```", "", body, flags=re.S)):
                target = (path.parent / link.split("#")[0]).resolve()
                if not target.exists():
                    errors.append(f"{where}: broken link {link}")
                elif folder.resolve() not in target.parents:
                    errors.append(f"{where}: link {link} leaves the skill folder")
        elif path.suffix == ".py":
            try:
                tree = ast.parse(body)
            except SyntaxError as exc:
                errors.append(f"{where}: does not compile ({exc})")
                continue
            local = {p.stem for p in path.parent.glob("*.py")}
            for node in ast.walk(tree):
                mods = [n.name for n in node.names] if isinstance(node, ast.Import) else \
                    [node.module] if isinstance(node, ast.ImportFrom) and node.module and not node.level else []
                for mod in (m.split(".")[0] for m in mods):
                    if STDLIB and mod not in STDLIB and mod not in local:
                        errors.append(f"{where}: imports {mod}, which is not in the standard library")
    return errors, warnings


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "skills")
    folders = sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith((".", "_"))) if root.is_dir() else []
    if not folders:
        print(f"ERROR  no skills found in {root}")
        return 1
    errors, warnings = [], []
    for folder in folders:
        e, w = check(folder)
        errors += e
        warnings += w
    for w in warnings:
        print(f"WARN   {w}")
    for e in errors:
        print(f"ERROR  {e}")
    print(f"{'FAIL' if errors else 'PASS'}: {len(folders)} skills, {len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
