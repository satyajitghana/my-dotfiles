#!/usr/bin/env python3
"""Digital rain for kitty, in gruvbox: two depth layers, glowing heads, mutating trails.

  rain.py [--fps 24] [--palette gruvbox|green|amber] [--seconds N] [--message TEXT]

Any key fades it out and restores the screen. Only changed cells are redrawn each frame,
and nothing runs once it exits. Bound to cmd+shift+m in kitty.conf (as an overlay).
"""
import math, os, random, select, shutil, signal, sys, termios, time, tty

PALETTES = {
    # gradient stops from the glowing head (t=1) down to nearly background (t~0)
    "gruvbox": [(0.00, (0x28, 0x28, 0x28)), (0.15, (0x3c, 0x38, 0x36)), (0.40, (0x79, 0x74, 0x0e)),
                (0.70, (0x98, 0x97, 0x1a)), (0.88, (0xb8, 0xbb, 0x26)), (0.96, (0xfa, 0xbd, 0x2f)),
                (1.00, (0xfb, 0xf1, 0xc7))],
    "green":   [(0.00, (0x0a, 0x0f, 0x0a)), (0.40, (0x00, 0x5f, 0x1f)), (0.80, (0x00, 0xc0, 0x40)),
                (0.95, (0x7d, 0xff, 0x9a)), (1.00, (0xe8, 0xff, 0xec))],
    "amber":   [(0.00, (0x1d, 0x20, 0x21)), (0.40, (0x7c, 0x3d, 0x0c)), (0.80, (0xd6, 0x5d, 0x0e)),
                (0.95, (0xfe, 0x80, 0x19)), (1.00, (0xff, 0xe6, 0xc0))],
}
GLYPHS = [chr(c) for c in range(0xFF66, 0xFF9E)] + list("0123456789") + list(":=*+-<>|¦╌ﾊﾐﾋｰ")
LEVELS = 24  # colour quantisation: fewer distinct colours -> fewer redraws


def arg(name, default):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def ramp(stops):
    out = []
    for i in range(LEVELS + 1):
        t = i / LEVELS
        for (a, ca), (b, cb) in zip(stops, stops[1:]):
            if a <= t <= b:
                f = (t - a) / (b - a) if b > a else 0
                out.append(tuple(round(x + (y - x) * f) for x, y in zip(ca, cb)))
                break
    return [f"\x1b[38;2;{r};{g};{b}m" for r, g, b in out]


class Drop:
    __slots__ = ("x", "y", "speed", "length", "layer")

    def __init__(self, x, rows, layer, start_above=True):
        self.x, self.layer = x, layer
        self.speed = random.uniform(0.35, 0.9) * (1.0 if layer == 0 else 0.45)
        self.length = random.randint(6, max(8, rows // 2)) * (1 if layer == 0 else 0.7)
        self.y = -random.uniform(0, rows) if start_above else random.uniform(0, rows)


def main():
    fps = float(arg("--fps", 24))
    colors = ramp(PALETTES.get(arg("--palette", "gruvbox"), PALETTES["gruvbox"]))
    seconds = float(arg("--seconds", 0))
    message = arg("--message", "")
    cols, rows = shutil.get_terminal_size((100, 30))
    out = sys.stdout
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)

    # cells: (row, col) -> [glyph, intensity, layer]; drawn: (row, col) -> (glyph, level) on screen
    cells, drawn = {}, {}
    drops = [Drop(x, rows, 0, False) for x in range(cols) if random.random() < 0.55]
    drops += [Drop(x, rows, 1, False) for x in range(cols) if random.random() < 0.35]
    msg_cells = {}
    if message:
        r0, c0 = rows // 2, max(0, (cols - len(message)) // 2)
        msg_cells = {(r0, c0 + i): ch for i, ch in enumerate(message[:cols])}

    def resize(*_):
        nonlocal cols, rows
        cols, rows = shutil.get_terminal_size((100, 30))
        cells.clear(); drawn.clear(); out.write("\x1b[2J")
    signal.signal(signal.SIGWINCH, resize)

    out.write("\x1b[?1049h\x1b[?25l\x1b[2J")  # alternate screen, hide cursor
    out.flush()
    tty.setcbreak(fd)
    start, frame, fading = time.monotonic(), 0, None
    try:
        while True:
            t0 = time.monotonic()
            if select.select([sys.stdin], [], [], 0)[0]:
                os.read(fd, 1024)
                fading = fading or t0
            if seconds and t0 - start > seconds:
                fading = fading or t0
            fade = 1.0 if not fading else max(0.0, 1 - (t0 - fading) / 0.35)
            if fading and fade <= 0:
                break

            # advance drops; heads light up their cell, far layer dimmer
            for d in drops:
                d.y += d.speed
                yi = int(d.y)
                if 0 <= yi < rows and 0 <= d.x < cols:
                    cells[(yi, d.x)] = [random.choice(GLYPHS), 1.0 if d.layer == 0 else 0.62, d.layer]
                if d.y - d.length > rows:
                    d.__init__(d.x, rows, d.layer)
            # keep column density roughly constant as the window changes
            if len(drops) < cols * 0.9 and random.random() < 0.3:
                drops.append(Drop(random.randrange(cols), rows, random.random() < 0.4))

            # decay trails; occasional mutation; message cells resolve out of the rain
            buf = []
            for key in list(cells):
                c = cells[key]
                c[1] *= 0.93 if c[2] == 0 else 0.9
                if c[1] < 0.04 and key not in msg_cells:
                    del cells[key]
                    continue
                if random.random() < 0.02:
                    c[0] = random.choice(GLYPHS)
            for key, ch in msg_cells.items():
                if frame > fps * 1.5:
                    cells[key] = [ch, 0.97, 0]

            # draw only what changed
            for key, (g, inten, _) in cells.items():
                r, col = key
                if r >= rows or col >= cols:
                    continue
                lvl = min(LEVELS, int(inten * fade * LEVELS))
                if drawn.get(key) != (g, lvl):
                    drawn[key] = (g, lvl)
                    buf.append(f"\x1b[{r + 1};{col + 1}H{colors[lvl]}{g}")
            for key in [k for k in drawn if k not in cells]:
                del drawn[key]
                buf.append(f"\x1b[{key[0] + 1};{key[1] + 1}H ")
            if buf:
                out.write("".join(buf))
                out.flush()
            frame += 1
            time.sleep(max(0.0, 1 / fps - (time.monotonic() - t0)))
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
        out.write("\x1b[0m\x1b[2J\x1b[?25h\x1b[?1049l")
        out.flush()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
