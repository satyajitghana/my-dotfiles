#!/usr/bin/env python3
"""Claude plan usage for the kitty status bar, from Anthropic's own usage endpoint: the same
numbers Claude Code's /usage screen shows (weekly, per-model weekly, and any session window).

Reads the Claude Code OAuth access token from the macOS Keychain ("Claude Code-credentials")
only for the request. The token is never printed, logged or cached; the cached file holds only
the percentages. The endpoint is internal and undocumented, so if it fails (offline, expired
login, changed shape) this falls back to the local token estimate in claude_usage.py, prefixed "~".

When tab_bar.py sets KITTY_STATUS_HOST (the focused window is on a server), the same request
runs ON that server with that server's own Claude Code login (~/.claude/.credentials.json): the
token never leaves the server, only the percentages come back. A server without a Claude login
shows the Mac's account instead.

Shows the weekly limit, plus the 5-hour session limit for accounts that have one.

Prints one line: {"text": "✳ 5h 40% · wk 62% ↻ Mon 22:30", "fg": "#rrggbb"}

Usage: claude_plan.py [--max-age SECONDS] [fallback args passed to claude_usage.py ...]
"""
import json, os, subprocess, sys, time, urllib.request
from datetime import datetime

URL = "https://api.anthropic.com/api/oauth/usage"
CACHE_DIR = os.path.expanduser("~/.cache/kitty-status")  # percentages only, one file per machine
SSH = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=4", "-o", "LogLevel=ERROR",
       "-o", "ControlMaster=auto", "-o", "ControlPath=~/.ssh/kst-%C", "-o", "ControlPersist=4h"]
# Runs on the server (python3 >= 3.6): reads that machine's Claude Code login, calls the endpoint
# there, prints only the limits. Prints {"none": true} when the machine has no Claude login.
REMOTE = r"""
import json, os, urllib.request, urllib.error
p = os.path.expanduser("~/.claude/.credentials.json")
try:
    tok = json.load(open(p))["claudeAiOauth"]["accessToken"]
except Exception:
    print(json.dumps({"none": True})); raise SystemExit
req = urllib.request.Request("https://api.anthropic.com/api/oauth/usage", headers={
    "Authorization": "Bearer " + tok, "anthropic-beta": "oauth-2025-04-20", "User-Agent": "kitty-status"})
del tok
try:
    d = json.load(urllib.request.urlopen(req, timeout=8))
except urllib.error.HTTPError as e:
    # 401: the stored token expired; Claude Code refreshes it the next time it is used there
    print(json.dumps({"stale": e.code == 401, "http": e.code})); raise SystemExit
print(json.dumps({"limits": d.get("limits"), "five_hour": d.get("five_hour")}))
"""
HERE = os.path.dirname(os.path.abspath(__file__))
COLORS = {"normal": "#fe8019", "warning": "#fabd2f", "critical": "#fb4934"}


def fetch():
    cred = subprocess.run(["security", "find-generic-password", "-s", "Claude Code-credentials", "-w"],
                          capture_output=True, text=True, timeout=5)
    if cred.returncode != 0:
        return None
    try:
        token = json.loads(cred.stdout)["claudeAiOauth"]["accessToken"]
    except Exception:
        return None
    req = urllib.request.Request(URL, headers={"Authorization": f"Bearer {token}",
                                               "anthropic-beta": "oauth-2025-04-20",
                                               "User-Agent": "kitty-status"})
    del token
    with urllib.request.urlopen(req, timeout=8) as r:
        data = json.load(r)
    return with_five_hour(data.get("limits"), data.get("five_hour"))


def with_five_hour(limits, five_hour):
    """The limits list, plus the top-level five_hour window when an account has one and the list
    does not already carry it."""
    limits = list(limits) if isinstance(limits, list) else []
    if isinstance(five_hour, dict) and five_hour.get("utilization") is not None and not any(is_session(l) for l in limits):
        u = float(five_hour["utilization"])
        limits.append({"kind": "five_hour", "percent": round(u), "percent_precise": u, "is_active": True,
                       "resets_at": five_hour.get("resets_at"), "severity": "normal"})
    return limits or None


def fetch_remote(host):
    r = subprocess.run(SSH + [host, "python3 -"], input=REMOTE, capture_output=True, text=True, timeout=15)
    if r.returncode == 255 and "mux" in r.stderr.lower():
        r = subprocess.run(SSH[:6] + ["-o", "ControlPath=none", host, "python3 -"], input=REMOTE,
                           capture_output=True, text=True, timeout=15)
    d = json.loads(r.stdout.strip().splitlines()[-1])
    if d.get("none"):
        return "none"
    if d.get("stale"):
        return "stale"
    return with_five_hour(d.get("limits"), d.get("five_hour"))


def is_session(lim):
    kind = lim.get("kind", "")
    return "session" in kind or "five" in kind or "hour" in kind


def label(lim):
    kind = lim.get("kind", "")
    scope = (lim.get("scope") or {}).get("model") or {}
    if scope.get("display_name"):
        return scope["display_name"]
    if kind.startswith("weekly"):
        return "wk"
    if "session" in kind or "five" in kind or "hour" in kind:
        return "5h"
    return kind.split("_")[0][:6] or "?"


def render(limits, show_all=False):
    # default: the 5-hour session limit (when the account has one) and the overall weekly limit;
    # --all adds the per-model weekly limits
    shown = [l for l in limits if (show_all and (l.get("is_active") or (l.get("percent") or 0) > 0))
             or l.get("kind") == "weekly_all" or is_session(l)]
    shown.sort(key=lambda l: 0 if is_session(l) else 1)
    if not shown:
        return None
    parts, worst, soonest = [], "normal", None
    for l in shown:
        pct = l.get("percent_precise", l.get("percent"))
        parts.append(f"{label(l)} {round(pct)}%")
        sev = l.get("severity", "normal")
        if list(COLORS).index(sev if sev in COLORS else "normal") > list(COLORS).index(worst):
            worst = sev
        if l.get("is_active") and l.get("resets_at"):
            t = datetime.fromisoformat(l["resets_at"]).astimezone()
            soonest = t if soonest is None or t < soonest else soonest
    if soonest:
        # the soonest reset is the one that matters (the 5-hour window when there is one)
        same_day = soonest.date() == datetime.now().date()
        parts[-1] += f" ↻ {soonest.strftime('%H:%M' if same_day else '%a %H:%M')}"
    pct_max = max(l.get("percent", 0) for l in shown)
    fg = COLORS["critical"] if pct_max >= 90 else COLORS["warning"] if pct_max >= 75 else COLORS.get(worst, COLORS["normal"])
    return {"text": "✳ " + " · ".join(parts), "fg": fg}


def display_name(host):
    """A short name for the status bar: the rt hosts-file name when the target matches one
    (203.0.113.7 -> gpubox), the full address for other IPs, else the first DNS label."""
    bare = host.split("@")[-1]
    try:
        for line in open(os.path.expanduser("~/.config/rt/hosts")):
            parts = line.split("#", 1)[0].split()
            if len(parts) >= 2 and parts[1].split("@")[-1] in (host, bare):
                return parts[0]
            if len(parts) >= 2 and parts[1] in (host, bare):
                return parts[0]
    except OSError:
        pass
    # also map an IP back to an ssh alias with that HostName (e.g. Host gpubox / HostName 203.0.113.7)
    try:
        cur = None
        for line in open(os.path.expanduser("~/.ssh/config")):
            w = line.split()
            if len(w) >= 2 and w[0].lower() == "host" and "*" not in w[1]:
                cur = w[1]
            elif len(w) >= 2 and w[0].lower() == "hostname" and w[1] == bare and cur and cur != bare:
                return cur
    except OSError:
        pass
    if bare.replace(".", "").isdigit():
        return bare
    return bare.split(".")[0]


def main():
    max_age = 60
    rest = sys.argv[1:]
    show_all = "--all" in rest
    rest = [a for a in rest if a != "--all"]
    if "--max-age" in rest:
        i = rest.index("--max-age"); max_age = int(rest[i + 1]); rest = rest[:i] + rest[i + 2:]
    host = os.environ.get("KITTY_STATUS_HOST")
    SSH.extend(json.loads(os.environ.get("KITTY_STATUS_SSH_OPTS") or "[]"))  # the port/jump/user the window used
    name = display_name(host) if host else ""
    CACHE = os.path.join(CACHE_DIR, f"claude-plan-{name or 'local'}.json")
    try:
        cached = json.load(open(CACHE))
        if time.time() - cached["at"] < max_age:
            print(json.dumps(cached["out"])); return
    except Exception:
        pass
    out = None
    try:
        limits = None
        if host:
            limits = fetch_remote(host)
            if limits == "none":      # no Claude login on that server: show the Mac's account
                limits, name = fetch(), ""
            elif limits == "stale":   # its token expired; never refreshed from here (that would rotate the login)
                print(json.dumps({"text": f"✳ {name} login idle (use claude there to refresh)", "fg": "#928374"}))
                return
        else:
            limits = fetch()
        out = render(limits, show_all) if limits else None
        if out and name:
            out["text"] = out["text"].replace("✳ ", f"✳ {name} ", 1)
    except Exception:
        out = None
    if out:
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        with open(CACHE + ".tmp", "w") as f:
            json.dump({"at": time.time(), "out": out}, f)
        os.replace(CACHE + ".tmp", CACHE)
        print(json.dumps(out)); return
    # fallback: local token estimate, marked as approximate
    r = subprocess.run([sys.executable, os.path.join(HERE, "claude_usage.py"), *rest], capture_output=True, text=True)
    try:
        d = json.loads(r.stdout.strip().splitlines()[-1])
        d["text"] = d["text"].replace("✳ ", "✳ ~", 1)
        print(json.dumps(d))
    except Exception:
        pass


if __name__ == "__main__":
    main()
