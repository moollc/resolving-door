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
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PYTHON_BIN = Path("@PYTHON@")
AUDITION_SCRIPT = Path("@SKILLS@") / "resolve-editing" / "scripts" / "resolve_audition.py"
WINDOWS = os.name == "nt"
LINUX = sys.platform.startswith("linux")
RESOLVE_MODULES = "/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules"


def esc(text):
    """Escape text for an AppleScript string."""
    return str(text).replace("\\", "\\\\").replace('"', '\\"')


def alert(title, message, buttons=("OK",), default="OK", critical=False):
    if WINDOWS:
        return alert_windows(title, message, buttons, critical)
    if LINUX:
        return alert_linux(title, message, buttons, critical)
    kind = "critical" if critical else "informational"
    btns = ", ".join('"%s"' % esc(b) for b in buttons)
    script = 'display alert "%s" message "%s" as %s buttons {%s} default button "%s"' % (
        esc(title), esc(message), kind, btns, esc(default))
    proc = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, encoding="utf-8")
    return proc.stdout


def alert_windows(title, message, buttons, critical):
    """A plain message box. With two buttons it asks a yes or no question about the first one."""
    import ctypes
    ask = len(buttons) > 1
    if ask:
        message += "\n\n%s?" % buttons[0]
    style = (0x4 if ask else 0x0) | (0x10 if critical else 0x40) | 0x10000 | 0x40000  # yes/no or OK, icon, in front of Resolve
    pressed = ctypes.windll.user32.MessageBoxW(None, str(message), str(title), style)
    return buttons[0] if ask and pressed == 6 else "OK"


def own_settings():
    """The environment without Resolve's own library folder and Python settings, which must not reach other programs."""
    return {k: v for k, v in os.environ.items() if k.upper() != "LD_LIBRARY_PATH" and not k.upper().startswith("PYTHON")}


def alert_linux(title, message, buttons, critical):
    """The desktop's own message box. Without one the message opens as a text file, so it is never lost."""
    env, ask = own_settings(), len(buttons) > 1
    order = ("kdialog", "zenity") if "KDE" in os.environ.get("XDG_CURRENT_DESKTOP", "") else ("zenity", "kdialog")
    tool = next((t for t in order if shutil.which(t)), None)
    if tool is None:
        note = Path(tempfile.gettempdir()) / "Audio_QC_message.txt"
        note.write_text("%s\n\n%s\n" % (title, message), encoding="utf-8")
        print("%s\n\n%s" % (title, message))
        show(note)
        return "OK"
    if tool == "zenity":
        kind = ["--question", "--ok-label=" + buttons[0], "--cancel-label=" + buttons[1]] if ask else ["--error" if critical else "--info"]
        cmd = ["zenity", *kind, "--no-markup", "--width=520", "--title=" + title, "--text=" + message]
    else:
        kind = ["--yesno", message, "--yes-label", buttons[0], "--no-label", buttons[1]] if ask else ["--error" if critical else "--msgbox", message]
        cmd = ["kdialog", "--title", title, *kind]
    pressed = subprocess.run(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
    return buttons[0] if ask and pressed == 0 else "OK"


def show(path):
    if WINDOWS:
        os.startfile(path)
    elif LINUX:
        try:
            subprocess.Popen(["xdg-open", str(path)], env=own_settings(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            print("Open this yourself: %s" % path)
    else:
        subprocess.run(["open", "-a", "TextEdit", str(path)])


def run():
    for need in (PYTHON_BIN, AUDITION_SCRIPT):
        if not need.is_file():
            alert("Audio QC", "Missing file: %s\nRun the Resolving Door installer again." % need, critical=True)
            return 1

    report_path = Path(tempfile.gettempdir()) / "Audio_QC_report.txt"
    folders = [str(AUDITION_SCRIPT.parent), str(AUDITION_SCRIPT.parents[2] / "resolve-core" / "scripts")]
    env_path = os.pathsep.join(folders if WINDOWS or LINUX else [RESOLVE_MODULES] + folders)
    env = {"PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin", "PYTHONPATH": env_path,
           "HOME": str(Path.home()), "PYTHONDONTWRITEBYTECODE": "1"}
    if WINDOWS or LINUX:
        env = own_settings()
        env.update(PYTHONPATH=env_path, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")

    # One analysis run gives both the JSON for the summary and the text report.
    try:
        res = subprocess.run([str(PYTHON_BIN), str(AUDITION_SCRIPT), "--json", "--text-file", str(report_path)],
                             capture_output=True, text=True, encoding="utf-8", env=env, check=True,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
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
        show(report_path)
    return 0


if __name__ == "__main__":
    sys.exit(run())
