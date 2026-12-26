#!/usr/bin/env python3
"""Resolve Workspace menu script: Audio QC

Runs an audio quality pass on the OPEN timeline (Workspace > Scripts > Audio QC):
- stereo phase and mono compatibility (phone, social, mono TV)
- clicks and pops at cut boundaries (clips with no fade)
- speech intelligibility (STOI) and speech against music on a phone-speaker simulation

Read-only: it changes nothing in the project. The checks are measured from the audio files; nothing is listened to.
The two paths below are filled in by the Resolving Door installer.
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

PYTHON_BIN = Path("@PYTHON@")
AUDITION_SCRIPT = Path("@SKILLS@") / "resolve-editing" / "scripts" / "resolve_audition.py"
RESOLVE_MODULES = "/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules"


def esc(text):
    """Escape text for an AppleScript string."""
    return str(text).replace("\\", "\\\\").replace('"', '\\"')


def alert(title, message, buttons=("OK",), default="OK", critical=False):
    kind = "critical" if critical else "informational"
    btns = ", ".join('"%s"' % esc(b) for b in buttons)
    script = 'display alert "%s" message "%s" as %s buttons {%s} default button "%s"' % (
        esc(title), esc(message), kind, btns, esc(default))
    proc = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    return proc.stdout


def run():
    for need in (PYTHON_BIN, AUDITION_SCRIPT):
        if not need.is_file():
            alert("Audio QC", "Missing file: %s\nRun the Resolving Door installer again." % need, critical=True)
            return 1

    report_path = Path(tempfile.gettempdir()) / "Audio_QC_report.txt"
    env_path = RESOLVE_MODULES + ":" + str(AUDITION_SCRIPT.parent) + ":" + str(AUDITION_SCRIPT.parents[2] / "resolve-core" / "scripts")
    env = {"PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin", "PYTHONPATH": env_path,
           "HOME": str(Path.home()), "PYTHONDONTWRITEBYTECODE": "1"}

    # One analysis run gives both the JSON for the summary and the text report.
    try:
        res = subprocess.run([str(PYTHON_BIN), str(AUDITION_SCRIPT), "--json", "--text-file", str(report_path)],
                             capture_output=True, text=True, env=env, check=True)
        data = json.loads(res.stdout)
    except subprocess.CalledProcessError as exc:
        tail = (exc.stderr or exc.stdout or "").strip().splitlines()[-3:]
        alert("Audio QC could not run", "\n".join(tail) or str(exc), critical=True)
        return 1
    except Exception as exc:  # unreadable output, missing interpreter
        alert("Audio QC could not run", str(exc), critical=True)
        return 1

    timeline = data.get("timeline", "Current timeline")
    layout = data.get("layout", {})
    phases = data.get("phases", [])
    clicks = data.get("clicks", [])
    cues = data.get("cues", [])

    skipped = data.get("skipped", [])

    # Only real stereo pairs count toward the phase verdict; INFO rows (multichannel, two-mic files) are not alarms.
    stereo = [p for p in phases if p.get("status") in ("PASS", "WARN", "CRITICAL")]
    worst_phase = min([p.get("correlation", 1.0) for p in stereo], default=1.0)
    if not stereo:
        phase_str = "No stereo files found to check"
    elif worst_phase >= 0.7:
        phase_str = "Mono compatible (worst %+.2f)" % worst_phase
    elif worst_phase >= 0.3:
        phase_str = "Wide stereo, probably safe (worst %+.2f)" % worst_phase
    else:
        phase_str = "CAUTION: possible mono cancellation (worst %+.2f)" % worst_phase
    n_info = len([p for p in phases if p.get("status") == "INFO"])
    if n_info:
        phase_str += "; %d file(s) not a stereo pair, see report" % n_info

    click_str = "No click hazards found" if not clicks else "%d cut(s) with no fade, not near silence" % len(clicks)

    tested = [c for c in cues if c.get("status") in ("PASS", "WARN")]
    untested = [c for c in cues if c.get("status") == "NOT TESTED"]
    warn_cues = [c for c in cues if c.get("status") == "WARN"]
    if not tested:
        trans_str = "No dialogue had music under it, so nothing was tested"
    elif not warn_cues:
        trans_str = "Speech stays clear against music on the phone simulation (%d tested)" % len(tested)
    else:
        trans_str = "%d of %d tested cue(s): music masks speech on the phone simulation" % (len(warn_cues), len(tested))
    if untested:
        trans_str += "; %d line(s) with no music, not tested" % len(untested)

    unique_skipped = {(s.get("track"), s.get("clip_name"), s.get("record_tc")) for s in skipped}
    skip_str = ("\nNot fully measured: %d clip(s), see report" % len(unique_skipped)) if skipped else ""
    tracks = lambda lst: ", ".join("A%s" % t for t in lst) or "none"

    problems = (bool(stereo) and worst_phase < 0.3) or bool(clicks) or bool(warn_cues)
    verdict = "Issues found: open the full report." if problems else "No issues found by these checks. Nothing was listened to."

    message = ("Dialogue tracks %s, music tracks %s (%s)\n\n"
               "Phase: %s\nClicks and pops: %s\nSpeech on phone: %s%s\n\n%s") % (
        tracks(layout.get("dialogue_tracks", [])), tracks(layout.get("music_tracks", [])), layout.get("source", ""),
        phase_str, click_str, trans_str, skip_str, verdict)

    answer = alert("Audio QC: " + timeline, message, buttons=("View full report", "OK"))
    if "View full report" in answer:
        subprocess.run(["open", "-a", "TextEdit", str(report_path)])
    return 0


if __name__ == "__main__":
    sys.exit(run())
