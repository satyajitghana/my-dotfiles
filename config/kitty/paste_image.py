# kitty kitten: Ctrl+V pastes a clipboard image into Claude Code on a remote machine too.
#
#   map ctrl+v  kitten paste_image.py
#
# Claude Code's own Ctrl+V reads the clipboard of the machine it runs on, so on a server (ssh,
# kitten ssh, an rt attach, tmux on the far side) it finds nothing. When the focused window is
# connected to a server and the Mac's clipboard holds an image, this saves the image as a PNG,
# copies it to /tmp/claude-paste/ on that server over the window's own ssh settings (port, jump
# host, key, -o options; for rt that is rt's warm shared connection), and pastes the file's path.
# Claude Code turns a pasted image path into an attached image, the same as Ctrl+V.
#
# Anything else (a local window, or no image on the clipboard) gets a plain Ctrl+V, so local
# Claude Code, shells and vim behave exactly as before.
import os
import subprocess
import sys
import tempfile
import time

from kittens.tui.handler import result_handler
from kitty.constants import config_dir

sys.path.insert(0, config_dir)  # kitty runs kittens without __file__
from split_here import remote_of  # noqa: E402  (same ssh detection as cmd+enter)

REMOTE_DIR = "/tmp/claude-paste"


def clipboard_png(path):
    """Write the clipboard image to path as PNG; False when the clipboard holds no image."""
    script = [
        "-e", "try",
        "-e", "set img to (the clipboard as «class PNGf»)",
        "-e", "on error",
        "-e", "try",
        "-e", "set img to (the clipboard as TIFF picture)",
        "-e", "on error",
        "-e", "return \"none\"",
        "-e", "end try",
        "-e", "end try",
        "-e", f"set f to open for access POSIX file \"{path}\" with write permission",
        "-e", "set eof f to 0",
        "-e", "write img to f",
        "-e", "close access f",
        "-e", "return \"ok\"",
    ]
    r = subprocess.run(["osascript", *script], capture_output=True, text=True, timeout=10)
    if r.stdout.strip() != "ok" or not os.path.getsize(path):
        return False
    # a TIFF (some apps copy only that) becomes a PNG; sips leaves a real PNG untouched
    subprocess.run(["sips", "-s", "format", "png", path, "--out", path], capture_output=True, timeout=10)
    return True


def main(args):
    pass


@result_handler(no_ui=True)
def handle_result(args, answer, target_window_id, boss):
    w = boss.window_id_map.get(target_window_id)
    if w is None:
        return

    here = ("--match", f"id:{target_window_id}")  # this window, whatever has focus by now

    def plain():
        boss.call_remote_control(w, ("send-key", *here, "ctrl+v"))

    host, opts = remote_of(w)
    if not host:
        return plain()

    fd, local = tempfile.mkstemp(suffix=".png", prefix="claude-paste-")
    os.close(fd)
    try:
        if not clipboard_png(local):
            return plain()
        name = time.strftime("%Y%m%d-%H%M%S") + f"-{os.getpid() % 1000:03d}.png"
        remote = f"{REMOTE_DIR}/{name}"
        cmd = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", *opts, host,
               f"mkdir -p {REMOTE_DIR} && cat > {remote}"]
        with open(local, "rb") as fh:
            r = subprocess.run(cmd, stdin=fh, capture_output=True, timeout=30)
        if r.returncode != 0:
            err = r.stderr.decode(errors="replace").strip().splitlines()[-1:] or ["ssh failed"]
            boss.call_remote_control(w, ("send-text", *here, f"# image paste failed: {err[0]}"))
            return
        # bracketed paste, so Claude Code sees a paste (and attaches the image) rather than typing
        boss.call_remote_control(w, ("send-text", *here, "--bracketed-paste=auto", remote + " "))
    finally:
        try:
            os.unlink(local)
        except OSError:
            pass
