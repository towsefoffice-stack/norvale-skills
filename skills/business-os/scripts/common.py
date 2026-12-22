"""Shared helpers for the Business OS scripts. Python 3.9+, stdlib only.

A business lives in one folder (default ./business, or --dir / $BOS_DIR):
  business-state.json   profile, targets, offer, projects, KPIs, renewals
  policy.json           what the agent may do alone (owner edits this)
  ledger.jsonl          money, append-only, hash-chained
  approvals.jsonl       requests / grants / uses, append-only, hash-chained
  gate_log.jsonl        every gate decision, append-only, hash-chained
  invoices.json, pipeline.json, do_not_contact.json
  STOP                  if this file exists, every external action is refused
"""
import contextlib
import hashlib
import json
import os
import sys
import tempfile
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

GENESIS = "0" * 64


class BosError(Exception):
    """A problem the user can fix. Printed without a traceback, exit 1."""


def add_dir_arg(parser):
    parser.add_argument("--dir", default=os.environ.get("BOS_DIR", "business"),
                        help="business folder (default: $BOS_DIR or ./business)")


def workspace(path):
    root = Path(path)
    if not root.is_dir():
        raise BosError(f"no business folder at {root}. Create one: init_business.py --dir {root} --name '...'")
    return root


def run(main):
    try:
        sys.exit(main())
    except BosError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
    except BrokenPipeError:
        sys.exit(0)


@contextlib.contextmanager
def lock(root):
    """Exclusive lock on the workspace so parallel runs cannot lose writes."""
    with open(Path(root) / ".lock", "a+b") as handle:
        try:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX)
        except ImportError:  # Windows
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
        try:
            yield
        finally:
            try:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_UN)
            except ImportError:
                import msvcrt
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


def _no_constants(name):
    raise ValueError(f"{name} is not a valid number")


def read_json(path, default=None):
    path = Path(path)
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"), parse_constant=_no_constants)
    except (ValueError, OSError) as exc:
        raise BosError(f"{path.name} is unreadable: {exc}")


def write_json(path, data):
    """Write to a temp file, then swap it in: a crash never leaves half a file."""
    path = Path(path)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False, allow_nan=False)
            handle.write("\n")
        os.replace(tmp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


def money(value, name="amount", allow_zero=False):
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        raise BosError(f"{name} must be a number, got {value!r}")
    if not amount.is_finite():
        raise BosError(f"{name} must be a finite number, got {value!r}")
    if amount < 0 or (amount == 0 and not allow_zero):
        raise BosError(f"{name} must be greater than zero, got {value}")
    if amount != amount.quantize(Decimal("0.01")):
        raise BosError(f"{name} has more than 2 decimal places: {value}")
    return amount.quantize(Decimal("0.01"))


def currency(value):
    code = str(value or "").strip().upper()
    if len(code) != 3 or not code.isascii() or not code.isalpha():
        raise BosError(f"currency must be a 3-letter code such as USD or BDT, got {value!r}")
    return code


def parse_date(value, name="date"):
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        raise BosError(f"{name} must be YYYY-MM-DD, got {value!r}")


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _digest(entry):
    body = {k: v for k, v in entry.items() if k != "hash"}
    text = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_chain(path):
    """Return the entries of a hash-chained log, or raise if it was altered."""
    path = Path(path)
    if not path.exists():
        return []
    entries, prev = [], GENESIS
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            raise BosError(f"{path.name} line {number} is not valid JSON: the log was edited or damaged")
        if not isinstance(entry, dict) or entry.get("prev") != prev or entry.get("hash") != _digest(entry):
            raise BosError(f"{path.name} line {number} does not match its hash: the log was edited, "
                           "reordered or damaged. Restore a backup or tell the owner")
        prev = entry["hash"]
        entries.append(entry)
    return entries


def append_chain(path, entry):
    """Append one entry. Call while holding lock()."""
    entries = read_chain(path)
    entry = dict(entry, prev=entries[-1]["hash"] if entries else GENESIS)
    entry["hash"] = _digest(entry)
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
        handle.flush()
        os.fsync(handle.fileno())
    return entry


def file_sha256(path):
    path = Path(path)
    if not path.is_file():
        raise BosError(f"file not found: {path}")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def norm_contact(value):
    value = str(value).strip().lower()
    for prefix in ("mailto:", "https://", "http://", "www."):
        if value.startswith(prefix):
            value = value[len(prefix):]
    if value.startswith("tel:") or (value[:1] in "+0123456789(" and "@" not in value and "/" not in value):
        digits = "".join(c for c in value if c.isdigit())
        if len(digits) >= 7:
            return digits.lstrip("0")
    return value.rstrip("/")


def load_dnc(root):
    entries = read_json(Path(root) / "do_not_contact.json", [])
    if not isinstance(entries, list) or not all(isinstance(e, dict) and e.get("identifier") for e in entries):
        raise BosError("do_not_contact.json must be a list of {identifier, reason, date}")
    return entries


def dnc_match(root, contact):
    """Return the blocking entry, if any. '@domain.com' blocks a whole domain."""
    target = norm_contact(contact)
    for entry in load_dnc(root):
        blocked = norm_contact(entry["identifier"])
        # +880 1711-000111 and 01711000111 are one phone: compare the last nine digits.
        same_phone = target.isdigit() and blocked.isdigit() and min(len(target), len(blocked)) >= 9 \
            and target[-9:] == blocked[-9:]
        if target == blocked or same_phone or (blocked.startswith("@") and target.endswith(blocked)):
            return entry
    return None


def fmt(amount, code=""):
    return f"{code + ' ' if code else ''}{Decimal(amount):,.2f}"
