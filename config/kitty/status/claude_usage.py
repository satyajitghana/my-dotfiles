#!/usr/bin/env python3
"""Claude Code usage for the kitty status bar, from Claude Code's own local session logs.

Reads ~/.claude/projects/**/*.jsonl incrementally (remembers each file's offset in
~/.cache/kitty-status/claude-usage.json, so after the first run it only parses new lines),
de-duplicates replies by message id + request id, and prints one line of JSON:

  {"text": "✳ 5h 1.2M ↻14:00 · 7d 38M", "fg": "#..."}

  5h  tokens in the current 5-hour usage window, and when that window resets
  7d  tokens over the last 7 days (rolling)

Tokens = input + output + cache writes. Cache reads are excluded: they are cheap and would
swamp the number. These are counts from your logs, not Anthropic's plan percentages (those
need your login token, which this deliberately never reads). Set limits in status.toml
(block_limit / week_limit, in tokens) to also show a percentage.

Usage: claude_usage.py [--block-limit N] [--week-limit N] [--root DIR]
"""
import json, os, sys, time
from datetime import datetime, timezone

ROOT = os.path.expanduser("~/.claude/projects")
CACHE = os.path.expanduser("~/.cache/kitty-status/claude-usage.json")
WEEK = 7 * 86400
BLOCK = 5 * 3600


def arg(name, default=None):
    if name in sys.argv:
        i = sys.argv.index(name)
        return sys.argv[i + 1] if i + 1 < len(sys.argv) else default
    return default


def parse_ts(s):
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


def load_cache():
    try:
        with open(CACHE) as f:
            c = json.load(f)
        if c.get("v") == 2:
            return c
    except Exception:
        pass
    return {"v": 2, "files": {}, "records": {}}


def scan(cache, root):
    now = time.time()
    files, records = cache["files"], cache["records"]
    seen_paths = set()
    for dirpath, _, names in os.walk(root):
        for n in names:
            if not n.endswith(".jsonl"):
                continue
            p = os.path.join(dirpath, n)
            try:
                st = os.stat(p)
            except OSError:
                continue
            if now - st.st_mtime > WEEK + 3600:
                continue
            seen_paths.add(p)
            prev = files.get(p)
            off = prev["off"] if prev and prev.get("ino") == st.st_ino and prev["off"] <= st.st_size else 0
            if off == st.st_size:
                continue
            with open(p, "rb") as f:
                f.seek(off)
                chunk = f.read()
            # only consume whole lines; a half-written last line is read next time
            end = chunk.rfind(b"\n") + 1
            for raw in chunk[:end].splitlines():
                if b'"usage"' not in raw or b'"assistant"' not in raw:
                    continue
                try:
                    d = json.loads(raw)
                except Exception:
                    continue
                m = d.get("message") or {}
                u = m.get("usage") or {}
                if d.get("type") != "assistant" or m.get("model") == "<synthetic>" or not u:
                    continue
                ts = parse_ts(d.get("timestamp", ""))
                if ts is None or now - ts > WEEK:
                    continue
                tok = int(u.get("input_tokens") or 0) + int(u.get("output_tokens") or 0) \
                    + int(u.get("cache_creation_input_tokens") or 0)
                if tok <= 0:
                    continue
                key = f'{m.get("id", "")}:{d.get("requestId", "")}'
                records[key] = [ts, tok]
            files[p] = {"off": off + end, "ino": st.st_ino}
    for p in list(files):
        if p not in seen_paths:
            del files[p]
    for k in [k for k, (ts, _) in records.items() if now - ts > WEEK]:
        del records[k]


def current_block(records, now):
    """Claude's usage windows: a 5-hour window opens at the hour of the first message after
    the previous window ends. Returns (tokens in the open window, its end) or (0, None)."""
    events = sorted(v for v in records.values() if now - v[0] <= 2 * BLOCK)
    start, total = None, 0
    for ts, tok in events:
        if start is None or ts >= start + BLOCK:
            start, total = ts - (ts % 3600), 0
        total += tok
    if start is None or now >= start + BLOCK:
        return 0, None
    return total, start + BLOCK


def human(n):
    for unit, d in (("B", 1e9), ("M", 1e6), ("k", 1e3)):
        if n >= d:
            return f"{n / d:.1f}{unit}".replace(".0", "")
    return str(n)


def main():
    root = arg("--root", ROOT)
    block_limit = float(arg("--block-limit", 0) or 0)
    week_limit = float(arg("--week-limit", 0) or 0)
    cache = load_cache()
    scan(cache, root)
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    tmp = CACHE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(cache, f)
    os.replace(tmp, CACHE)

    now = time.time()
    block, ends = current_block(cache["records"], now)
    week = sum(t for _, t in cache["records"].values())
    parts = []
    if ends:
        amount = f"{block / block_limit:.0%}" if block_limit else human(block)
        parts.append(f"5h {amount} ↻ {datetime.fromtimestamp(ends).strftime('%H:%M')}")
    else:
        parts.append("5h idle")
    # with a limit set, the percentage replaces the raw token count
    parts.append(f"7d {week / week_limit:.0%}" if week_limit else f"7d {human(week)}")
    hot = (block_limit and block / block_limit > 0.8) or (week_limit and week / week_limit > 0.8)
    print(json.dumps({"text": "✳ " + " · ".join(parts), "fg": "#fb4934" if hot else "#fe8019"}))


if __name__ == "__main__":
    main()
