#!/usr/bin/env python3
"""Resolve Tool: one command for dialogue search, selects, stills and audio audit (installed as `resolve-tool` in the bundle's bin folder).

Read resolve-core first (hard rules, guard.py snapshot/diff around every write). Run `resolve-tool <command> -h`."""

import os
import sys
import subprocess
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
CORE_SCRIPTS = SCRIPTS_DIR.parent.parent / "resolve-core" / "scripts"
PYTHON_BIN = Path(sys.executable)
RESOLVE_MODULES = "/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules"

COMMANDS = {
    "search": ("resolve_search.py", "Phrase search in native transcripts (coverage line first). Read-only"),
    "index": ("resolve_indexer.py", "Update the transcript cache; --coverage shows what has no transcript. Read-only"),
    "stringout": ("resolve_stringout.py", "Selects timeline from a phrase. Use --mic-track and --speaker for isolation or omit both for native sync; --dry-run first; never deletes"),
    "view": ("resolve_viewer.py", "Stills and contact sheets via ExportFrame, no viewer jump. Read-only"),
    "audio": ("resolve_audio_auditor.py", "Loudness audit of the OPEN timeline; --apply writes clip gain with readback"),
    "lint": ("resolve_linter.py", "Pre-flight project & timeline validation (offline media, gaps, fps, codecs)"),
    "diff": ("resolve_diff.py", "Structural AST diff between timelines or against saved JSON snapshots"),
    "music-cut": ("resolve_music_cut.py", "Splice-based musical retargeting to exact duration preserving composed outro"),
    "audition": ("resolve_audition.py", "Psychoacoustic audit (STOI speech intelligibility, phone speaker simulation, phase, clicks)"),
}
ALIASES = {
    "viewer": "view",
    "level": "audio",
    "linter": "lint",
    "compare": "diff",
    "music": "music-cut",
    "retarget": "music-cut",
    "psychoacoustic": "audition",
    "qc": "audition",
    "audio-qc": "audition",
}


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print("Usage: resolve-tool <command> [options]\n")
        for k, (_, d) in COMMANDS.items():
            print("  %-10s %s" % (k, d))
        print("\nNever deletes. Never switches the editor's open timeline except stringout --ok-to-switch (restored).")
        sys.exit(0)
    cmd = ALIASES.get(sys.argv[1].lower(), sys.argv[1].lower())
    if cmd not in COMMANDS:
        print("Unknown command '%s'. Available: %s" % (cmd, ", ".join(COMMANDS)))
        sys.exit(1)
    target = SCRIPTS_DIR / COMMANDS[cmd][0]
    env = dict(os.environ)
    parts = [*([RESOLVE_MODULES] if sys.platform == "darwin" else []), str(SCRIPTS_DIR), str(CORE_SCRIPTS)]
    if os.environ.get("PYTHONPATH"):
        parts.append(os.environ["PYTHONPATH"])
    env["PYTHONPATH"] = os.pathsep.join(parts)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    sys.exit(subprocess.run([str(PYTHON_BIN), str(target)] + sys.argv[2:], env=env).returncode)


if __name__ == "__main__":
    main()
