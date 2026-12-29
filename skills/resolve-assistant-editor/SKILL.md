---
name: resolve-assistant-editor
description: End-to-end Assistant Editor (AE) ingest-to-rough-cut workflow in DaVinci Resolve. Overarching generic pipeline with mandatory ask gates (house defaults vs custom, project create/conflict check, audio channel mapping for synced clips, Proxymity burn-in overlay & LUT selection), followed by transcription, visual Description logging and rough selects/block-ID timelines. Read resolve-core first.
---

# Assistant Editor Workflow in DaVinci Resolve

Read [resolve-core](../resolve-core/SKILL.md) first: its Never list, write checklist, guarded scripts and report format govern every step here.

## Confirm the shoot settings

1. **House Defaults vs. Custom Gate:**
   - Before ingest or project changes, check [house-style.md](references/house-style.md) and use any choices the user has already supplied. Ask about missing choices:
     *"Do you want to run this with your usual house defaults (`references/house-style.md`), or customize project naming, audio channel mapping and Proxymity overlay settings for this shoot?"*

2. **Project Gate:**
   - Create a new Resolve project **only** if one is not already open and named for this shoot.
   - If a project is already open or a project with the target name already exists, **STOP and ask before proceeding** (switch, reuse, or create a new name).

3. **Audio Sync & Channel Mapping Gate (BEFORE Proxies):**
   - Run waveform/TC sync (`AutoSyncAudio`), then inspect both embedded camera channels and linked recorder channels (`GetAudioMapping()`).
   - **Confirm how channels should be mapped (`OUT 1..N`)** before generating proxies (for example: `OUT 1-2 = Zoom F6 boom/lav`, `OUT 3-4 = Cam 1-2`), because Proxymity caps proxy audio tracks to the source camera file's own channel count so `LinkProxyMedia` succeeds.

4. **Proxymity Overlay & Look Gate:**
   - **Confirm which burn-in overlay preset** to use (and whether burn-in goes on Resolve-linked proxies, client dailies reels only, or both) and **which LUT/look** (e.g., gentle shadow lift for S-Cinetone vs. Rec.709 conversion for Log) before encoding the full batch.

---

## Standard Pipeline Order

1. **DIT Folder Check (Non-Destructive):**
   - Cards still to be copied: run `resolve-core/scripts/companions.py cards` and follow what it prints (DITCopy when it is installed, one offer when it is not).
   - Preserve raw camera card trees (`PRIVATE/`, `XDROOT/`) and recorder folders inside chronologically sortable shoot folders. Isolate stray/off-date files into a clearly labeled subfolder (never delete).
2. **Project & Bins:**
   - Verify Project Gate, create project + root bins (`references/house-style.md` or user-specified) and import camera and audio cards into shoot-labeled sub-bins.
3. **Audio Sync (`AutoSyncAudio`) & Channel Mapping:**
   - Check for clock offsets (e.g., 12h AM/PM shift) and pair overlapping clips by shifted TC window before calling `AutoSyncAudio(..., AUDIO_SYNC_WAVEFORM)`; fall back to 1-by-1 if a batch returns `False`.
   - Confirm Channel Mapping Gate (`OUT 1..N`).
4. **Native Transcription (`TranscribeAudio()`):**
   - Ensure Resolve is on `media` or `edit` (`TranscribeAudio()` returns `False` on `deliver`).
   - Run sequentially (Resolve queues one job at a time), save transcripts to JSON and `pm.SaveProject()`.
5. **Proxymity Proxies & Dailies Reels (Background While Editing):**
   - Run `resolve-core/scripts/companions.py proxies` first and follow what it prints. Without Proxymity make plain proxies as `resolve-media-management/references/proxies.md` says and skip the Proxymity steps below.
   - Confirm Overlay & Look Gate on a 2-clip pilot first.
   - Run via `Workspace > Scripts > Proxymity` or headless `proxymity` (`~/Library/Application Support/Proxymity/venv/bin/python`).
   - **Polyphonic WAV workaround (`proxymity/production.py:145`):** Consolidate same-path/same-offset `1`-channel `linked_audio` entries into `1xNch` in the snapshot and wrap `iter_production_specs` per clip with `try/except StageError`.
   - Link proxies with `LinkProxyMedia` and build clearly labeled review reels (Interviews vs. B-roll) via `proxymity.reel.make_reels`.
6. **Visual Metadata Logging (`Description`):**
   - Generate `ffmpeg` head/mid/tail contact strips, stack ~10 per labeled page (`manifest.json`), run a 3-clip pilot then batch-tag with the approved local review tool and write + read back `Description` (for global Media Pool search), `Keywords` and `Comments`.
7. **Themed Selects & Block-ID Timelines:**
   - Map transcripts against the script outline/brief in a selects plan (`selects_plan.json` with exact sentence-bounded timestamps), then build the shoot cut timeline (main block + Opening/Closing selects further down) and the master block-ID overview timeline.

## Plain defaults
For a user without house defaults, use the neutral folder, bin and naming layout in [project setup](references/project-setup.md).
