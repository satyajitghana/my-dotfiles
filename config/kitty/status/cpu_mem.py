#!/usr/bin/env python3
"""CPU load and memory in use for the kitty status bar, for whichever machine the focused
window is on. tab_bar.py sets KITTY_STATUS_HOST to the focused window's ssh target; without it
this reports the Mac.

  Mac:     (load avg / cores)  memory = (active + wired + compressed) / total, as Activity Monitor
  Remote:  one ssh round trip over a shared connection (~50 ms): /proc/loadavg, nproc,
           MemAvailable/MemTotal, and the first GPU's utilisation and memory when nvidia-smi exists.
           Shown with the host's name in front.
"""
import json, os, re, subprocess

CHIP, MEM, GPU = "\U000f061a", "\U000f035b", "\U000f08ae"  # nf-md-chip, memory, expansion-card
SSH = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=3", "-o", "LogLevel=ERROR",
       "-o", "ControlMaster=auto", "-o", "ControlPath=~/.ssh/kst-%C", "-o", "ControlPersist=4h"]
REMOTE = ("cat /proc/loadavg; nproc; grep -E '^(MemTotal|MemAvailable):' /proc/meminfo; "
          "command -v nvidia-smi >/dev/null && nvidia-smi --query-gpu=utilization.gpu,memory.used,memory.total "
          "--format=csv,noheader,nounits 2>/dev/null | head -1")


def local():
    out = subprocess.run(["vm_stat"], capture_output=True, text=True, timeout=2).stdout
    page = int(re.search(r"page size of (\d+)", out).group(1))
    def pages(name):
        m = re.search(rf"{name}:\s+(\d+)", out)
        return int(m.group(1)) if m else 0
    used = (pages("Pages active") + pages("Pages wired down") + pages("Pages occupied by compressor")) * page
    total = int(subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True, timeout=2).stdout)
    return os.getloadavg()[0], os.cpu_count() or 1, used / total, None


def remote(host):
    r = subprocess.run(SSH + [host, REMOTE], capture_output=True, text=True, timeout=6)
    if r.returncode == 255 and re.search(r"mux|master|control", r.stderr, re.I):  # stale shared socket
        r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=3", "-o", "LogLevel=ERROR",
                            "-o", "ControlPath=none", host, REMOTE], capture_output=True, text=True, timeout=6)
    lines = r.stdout.strip().splitlines()
    load = float(lines[0].split()[0])
    cores = int(lines[1])
    mem = {k: int(v) for k, v in re.findall(r"^(MemTotal|MemAvailable):\s+(\d+)", r.stdout, re.M)}
    used = 1 - mem["MemAvailable"] / mem["MemTotal"]
    gpu = None
    if len(lines) > 4 and "," in lines[-1]:
        u, mu, mt = (float(x) for x in lines[-1].split(","))
        gpu = (u / 100, mu / mt)
    return load, cores, used, gpu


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


host = os.environ.get("KITTY_STATUS_HOST")
SSH += json.loads(os.environ.get("KITTY_STATUS_SSH_OPTS") or "[]")  # the port/jump/user the window used
try:
    load, cores, mem, gpu = remote(host) if host else local()
except Exception:
    print(json.dumps({"text": f"{display_name(host)} ?" if host else "", "fg": "#928374"}))
    raise SystemExit
name = display_name(host) if host else ""
text = f"{CHIP} {load:.1f}  {MEM} {mem:.0%}"
if gpu:
    text += f"  {GPU} {gpu[0]:.0%}·{gpu[1]:.0%}"
if name:
    text = f"{name}  {text}"
hot = load / cores > 0.8 or mem > 0.85 or (gpu and gpu[1] > 0.9)
print(json.dumps({"text": text, "fg": "#fb4934" if hot else ("#d3869b" if host else "#83a598")}))
