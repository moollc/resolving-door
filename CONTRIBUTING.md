# Contributing to Resolving Door

Forks and pull requests are welcome. These scripts and skills change real projects, so a few rules are fixed.

## The rules every change must keep
1. **Never delete.** Scripts disable, move aside or unlink; they do not remove an editor's clips, files or timelines. Installers move replaced files aside (`*.old-<time>`).
2. **Guard every write.** A script that changes a project must be usable between `guard.py snapshot` and `guard.py diff`, read back what it wrote and print what it did. A script that fails prints STOP or FAIL and exits 1 without half-finishing.
3. **Do not touch what the editor has open.** No timeline or page switching, no keyboard shortcuts, no taking focus, unless the command says so and needs an explicit flag.
4. **Say what was checked.** Claims in a skill or a report are tagged: read back from Resolve, looked at in stills, measured from files, not listened to, or not proven. "The API returned True" is not proof.
5. **Dry run first** where a write is large (`--dry-run`).
6. **No personal data.** No real paths, usernames, clip, client or project names, emails or tokens. Use placeholders; the installer fills in `@SKILLS@` and `@PYTHON@`.

## Skill files (Markdown) are code
Assistants follow `SKILL.md` and reference files. A change there changes what an assistant does on every machine that installs this. Keep instructions narrow and verifiable; do not add steps that run downloaded code, send data off the machine, or loosen the rules above. The one download is `updates.py`: only after the user says yes, only our own release and only when its checksum matches.

## Sharing what your copy learned
Nobody has to share anything and nothing is ever collected. If your Resolving Door has learned a way of working that you think others would like, `learn.py share` writes it out without job names. Read it, take out anything private and open a pull request with it. The maintainers decide whether it goes into the skills.

## A good pull request
- Says which Resolve version and system you tested on and exactly what you ran and saw. If you could not test something, say so.
- Keeps one change per request, with the tested commands in the description.
- Adds or updates the reference note for any new API fact, tagged measured or inferred.
- Passes `./push-checks.sh` (builds the zip, checks required files, scans for personal strings, parses every script). It is a zsh script, so `bash` can't run it.

## Licence
By contributing you agree your work is released under Apache License 2.0, like the rest of the project. Third-party code keeps its own licence: see `NOTICE`, `CREDITS.md` and `THIRD_PARTY/`. Do not copy code in without its licence and a credit entry.
