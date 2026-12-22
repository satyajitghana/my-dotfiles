#!/usr/bin/env python3
"""Now playing in Spotify or Music, for the kitty status bar. Prints nothing when neither is
playing. Never launches an app: it only asks apps that are already running."""
import json, subprocess

SCRIPT = '''
on track_of(appName)
  if application appName is running then
    tell application appName
      if player state is playing then return (artist of current track) & " – " & (name of current track)
    end tell
  end if
  return ""
end track_of
set t to track_of("Spotify")
if t is "" then set t to track_of("Music")
return t
'''
try:
    out = subprocess.run(["osascript", "-e", SCRIPT], capture_output=True, text=True, timeout=3).stdout.strip()
except Exception:
    out = ""
if out:
    if len(out) > 34:
        out = out[:33] + "…"
    print(json.dumps({"text": "♪ " + out, "fg": "#b8bb26"}))
