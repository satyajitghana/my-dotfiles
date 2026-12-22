# kitty kitten: bspwm-style split ("split along the longer side") that opens on the right machine.
#
#   map cmd+enter        kitten split_here.py            same machine as the focused window
#   map cmd+shift+enter  kitten split_here.py --local    always a shell on this Mac
#
# "Same machine": if the focused window is running ssh (plain ssh, kitten ssh, or an rt attach,
# even when tmux is running there), the new pane is a fresh shell on that server, reusing the
# port, jump host, user, key and -o options the window connected with. It never re-attaches to the
# same tmux session. Otherwise the new pane is a local shell in the focused window's folder.
import os

from kittens.tui.handler import result_handler

KITTEN = "/Applications/kitty.app/Contents/MacOS/kitten"
ARG_OPTS = set("BbcDEeFIiJLlmOoPpQRSWw")   # ssh options that take a value
KEEP = {"p", "J", "i", "l", "o", "F"}       # the ones that decide where/how to connect


def ssh_target(args):
    i, opts = 0, []
    while i < len(args):
        a = args[i]
        if a == "--kitten":
            i += 2; continue
        if a.startswith("-") and len(a) > 1:
            flag = a[1:]
            if len(flag) == 1 and flag in ARG_OPTS:
                if flag in KEEP and i + 1 < len(args):
                    opts += [a, args[i + 1]]
                i += 2
            else:
                if flag[0] in KEEP and len(flag) > 1:
                    opts.append(a)
                i += 1
            continue
        return a, opts
    return None, []


def remote_of(window):
    try:
        for p in window.child.foreground_processes:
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
            if "-N" in args:
                continue
            host, opts = ssh_target(args)
            if host:
                return host, opts
    except Exception:
        pass
    return None, []


def main(args):
    pass


@result_handler(no_ui=True)
def handle_result(args, answer, target_window_id, boss):
    w = boss.window_id_map.get(target_window_id)
    if w is None:
        return
    local = "--local" in args
    host, opts = (None, []) if local else remote_of(w)
    boss.call_remote_control(w, ("goto-layout", "splits"))
    base = ("launch", "--location=split", "--env", "KITTY_NO_WELCOME=1")
    if host:
        # a fresh login shell on the same server (not the tmux session the window is attached to)
        boss.call_remote_control(w, base + ("--title", host, KITTEN, "ssh", *opts, host))
    elif local and remote_of(w)[0]:
        boss.call_remote_control(w, base + ("--cwd", os.path.expanduser("~")))
    else:
        boss.call_remote_control(w, base + ("--cwd=current",))
