#!/usr/bin/env python3
"""Battery level and charging state from `pmset -g batt`, for the kitty status bar."""
import json, re, subprocess

out = subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True, timeout=2).stdout
m = re.search(r"(\d+)%;\s*([a-z ]+);", out)
if m:
    pct, state = int(m.group(1)), m.group(2).strip()
    if "AC Power" in out or state in ("charging", "charged", "finishing charge"):
        icon = "\U000f0084"
    else:
        icon = "\U000f0079" if pct > 80 else "\U000f007f" if pct > 50 else "\U000f007c" if pct > 20 else "\U000f007a"
    fg = "#b8bb26" if pct > 50 else "#fabd2f" if pct > 20 else "#fb4934"
    print(json.dumps({"text": f"{icon} {pct}%", "fg": fg}))
