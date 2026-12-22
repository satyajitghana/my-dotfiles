# Custom kitty tab bar: kitty's slanted powerline tabs on the left, and a configurable status
# on the right, defined in ~/.config/kitty/status.toml.
#
# Each status segment is a command run in a background thread on its own interval, so a slow
# provider can never block typing; the tab bar only draws what the last run printed. kitty
# redraws the tab bar only when tabs change, so a 5 s timer marks it dirty to pick up new values.
# Any exception here makes kitty fall back to its built-in tab bar.
import json
import os
import shutil
import subprocess
import threading
import time
import tomllib
from datetime import datetime

from kitty.boss import get_boss
from kitty.fast_data_types import Screen, add_timer
from kitty.tab_bar import DrawData, ExtraData, TabBarData, as_rgb, draw_tab_with_powerline
from kitty.utils import color_as_int

CONFIG = os.path.expanduser("~/.config/kitty/status.toml")
DEFAULT_FG, DEFAULT_BG = 0xEBDBB2, 0x3C3836
PATH = os.pathsep.join(["/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin", os.environ.get("PATH", "")])

_segments: list = []          # parsed config
_values: dict = {}            # name -> (text, fg)
_context = {"host": None}     # ssh target of the focused window, or None when it is local

# ssh options that take a value, so the destination can be told apart from them
_SSH_ARG_OPTS = set("BbcDEeFIiJLlmOoPpQRSWw")


# options worth repeating when the status bar connects to the same machine
_SSH_KEEP = {"p", "J", "i", "l", "o", "F"}


def _ssh_target(args, with_opts=False):
    """The destination in an ssh argument list (after the program name), or None.
    with_opts: also return the connection options (port, jump host, identity, user, -o, config)."""
    i, opts = 0, []
    while i < len(args):
        a = args[i]
        if a == "--kitten":          # kitten ssh's own option
            i += 2; continue
        if a.startswith("-") and len(a) > 1:
            flag = a[1:]
            if len(flag) == 1 and flag in _SSH_ARG_OPTS:
                if flag in _SSH_KEEP and i + 1 < len(args):
                    opts += [a, args[i + 1]]
                i += 2
            else:
                if flag[0] in _SSH_KEEP and len(flag) > 1:   # attached form, e.g. -p5155
                    opts.append(a)
                i += 1
            continue
        return (a, opts) if with_opts else a
    return (None, []) if with_opts else None


def _active_host():
    """If the focused kitty window is running ssh (plain, kitten ssh, or an rt attach), its target."""
    try:
        w = get_boss().active_window
        if w is None:
            return None
        for p in w.child.foreground_processes:
            cmd = p.get("cmdline") or []
            if not cmd:
                continue
            exe = os.path.basename(cmd[0])
            if exe == "kitten" and len(cmd) > 1 and cmd[1] == "ssh":
                args = cmd[2:]
            elif exe == "ssh":
                args = cmd[1:]
            else:
                continue
            if "-N" in args:          # a tunnel, not a shell on that machine
                continue
            t, opts = _ssh_target(args, with_opts=True)
            if t:
                _context["opts"] = opts
                return t
    except Exception:
        pass
    return None
_started = False
_timer = None


def _hex(s, default):
    try:
        return int(str(s).lstrip("#"), 16)
    except Exception:
        return default


def _load_config():
    try:
        with open(CONFIG, "rb") as f:
            cfg = tomllib.load(f)
    except Exception:
        cfg = {"segment": [{"name": "clock", "command": "builtin:clock"}]}
    segs = []
    for s in cfg.get("segment", []):
        cmd = s.get("command")
        if isinstance(cmd, list) and cmd:
            exe = shutil.which(os.path.expanduser(cmd[0]), path=PATH) or cmd[0]
            cmd = [exe] + [os.path.expanduser(a) for a in cmd[1:]]
        segs.append({
            "name": s.get("name", str(cmd)), "command": cmd, "interval": float(s.get("interval", 30)),
            "fg": _hex(s.get("fg"), DEFAULT_FG), "bg": _hex(s.get("bg"), DEFAULT_BG),
            "format": s.get("format", "%H:%M"), "next": 0.0, "priority": int(s.get("priority", 1)),
            # context = true: the segment is told the focused window's ssh host (KITTY_STATUS_HOST)
            # and re-runs at once when focus moves to another machine
            "context": bool(s.get("context", False)),
        })
    return segs


def _run(seg):
    env = {**os.environ, "PATH": PATH}
    if seg["context"] and _context["host"]:
        env["KITTY_STATUS_HOST"] = _context["host"]
        env["KITTY_STATUS_SSH_OPTS"] = json.dumps(_context.get("opts") or [])
    try:
        out = subprocess.run(seg["command"], capture_output=True, text=True, timeout=max(8, seg["interval"]),
                             env=env).stdout.strip().splitlines()
        line = out[-1] if out else ""
        if line.startswith("{"):
            d = json.loads(line)
            return d.get("text", ""), _hex(d.get("fg"), seg["fg"])
        return line, seg["fg"]
    except Exception:
        return _values.get(seg["name"], ("", seg["fg"]))  # keep the last good value


def _config_mtime():
    try:
        return os.stat(CONFIG).st_mtime
    except OSError:
        return 0.0


def _worker():
    global _segments
    seen = _config_mtime()
    while True:
        # status.toml is re-read whenever it changes, so edits apply within a second
        mtime = _config_mtime()
        if mtime != seen:
            seen = mtime
            _segments = _load_config()
            _values.clear()
        now = time.monotonic()
        for seg in list(_segments):
            if seg["command"] == "builtin:clock" or now < seg["next"]:
                continue
            seg["next"] = now + seg["interval"]
            _values[seg["name"]] = _run(seg)
        time.sleep(1)


def _redraw(_timer_id):
    for tm in get_boss().all_tab_managers:
        tm.mark_tab_bar_dirty()


def _start():
    global _started, _segments, _timer
    if _started:
        return
    _started = True
    _segments = _load_config()
    threading.Thread(target=_worker, name="kitty-status", daemon=True).start()
    _timer = add_timer(_redraw, 2.0, True)  # also how quickly a focus change to another machine is noticed


def _draw_status(draw_data: DrawData, screen: Screen) -> None:
    bar_bg = color_as_int(draw_data.default_bg)
    items = []
    for seg in _segments:
        if seg["command"] == "builtin:clock":
            text, fg = datetime.now().strftime(seg["format"]), seg["fg"]
        else:
            text, fg = _values.get(seg["name"], ("", seg["fg"]))
        if text:
            items.append((fg, seg["bg"], f" {text} ", seg["priority"]))
    # when space is short, drop the lowest-priority segment first (leftmost among equals)
    while items and screen.cursor.x + sum(len(t) + 1 for _, _, t, _ in items) + 2 >= screen.columns:
        items.pop(min(range(len(items)), key=lambda i: (items[i][3], i)))
    if not items:
        return
    screen.cursor.x = screen.columns - sum(len(t) + 1 for _, _, t, _ in items)
    prev_bg = bar_bg
    for fg, bg, text, _ in items:
        screen.cursor.fg, screen.cursor.bg = as_rgb(bg), as_rgb(prev_bg)
        screen.draw("")
        screen.cursor.fg, screen.cursor.bg = as_rgb(fg), as_rgb(bg)
        screen.draw(text)
        prev_bg = bg


def draw_tab(
    draw_data: DrawData, screen: Screen, tab: TabBarData, before: int,
    max_tab_length: int, index: int, is_last: bool, extra_data: ExtraData,
) -> int:
    _start()
    end = draw_tab_with_powerline(draw_data, screen, tab, before, max_tab_length, index, is_last, extra_data)
    if is_last:
        host = _active_host()
        if host != _context["host"]:
            # focus moved to another machine: drop that machine's stale values and refresh now
            _context["host"] = host
            for seg in _segments:
                if seg["context"]:
                    seg["next"] = 0.0
                    _values.pop(seg["name"], None)
        _draw_status(draw_data, screen)
    return end
