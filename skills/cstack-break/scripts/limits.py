"""Read T3's local quota cache without refreshing accounts or spending reset credits."""

import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path


def timestamp(value):
    if isinstance(value, str):
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if dt.tzinfo:
                return dt
        except ValueError:
            pass
    return None


def windows_for(provider, windows):
    # Only common subscription windows. A separate model's cap cannot block this review.
    labels = {"session", "weekly", "monthly"}
    for window in windows:
        if window.get("kind") not in labels:
            continue
        if provider == "claude" and window.get("id") not in ("five_hour", "seven_day"):
            continue
        if provider == "codex" and window.get("id") not in ("primary", "secondary"):
            continue
        if provider == "gemini" and window.get("label", "").lower() not in labels | {"gemini"}:
            continue
        yield window


def check_limits(targets):
    home = Path(os.environ.get("T3CODE_HOME") or Path.home() / ".t3")
    cli = os.environ.get("T3CODE_CLI_PATH") or shutil.which("t3") or str(home / "bin/t3")
    try:
        environment = (home / "userdata/environment-id").read_text().strip()
        raw = subprocess.check_output([cli, "usage", "limits"], stderr=subprocess.DEVNULL, timeout=10)
        accounts = {a["id"]: a.get("limits") for a in json.loads(raw)["accounts"]}
    except (OSError, subprocess.SubprocessError, KeyError, ValueError, TypeError):
        print("T3 quota cache unavailable. Remaining quota unknown.", file=sys.stderr)
        return

    now = datetime.now(timezone.utc)
    blocked = []
    for name, row in targets.items():
        pid = row["target"]["providerInstanceId"]
        limits = accounts.get(f"{environment}:{pid}") or {}
        checked = timestamp(limits.get("checkedAt"))
        usable = False
        if checked and timedelta(0) <= now - checked <= timedelta(minutes=15):
            for window in windows_for(row["provider"], limits.get("windows") or []):
                reset = timestamp(window.get("resetsAt"))
                if reset and reset <= now:
                    continue
                remaining = window.get("remainingPercent")
                if type(remaining) not in (float, int):
                    continue
                usable = True
                if remaining <= 0:
                    when = reset.isoformat() if reset else "unknown"
                    blocked.append(f"{name} ({pid}) {window['kind']} exhausted, reset {when}")
        if not usable:
            print(f"{name} ({pid}): no fresh applicable quota reading", file=sys.stderr)
    if blocked:
        raise ValueError("Quota blocked. " + " | ".join(blocked))
