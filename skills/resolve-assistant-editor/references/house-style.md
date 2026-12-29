# Assistant Editor House Defaults

These are example defaults for `resolve-assistant-editor`. Always confirm at the start of a job whether to apply these defaults or customize for the shoot.

## 1. Disk & Project Naming
- **Disk root structure (preserve raw card trees inside):**
  - `VID/<Client>-<YYMMDD>-<Location>-<Cam>-<Card>-<DP>/` (e.g. `ABC-260101-Town-FX6-C01-JD/PRIVATE/...`)
  - `AUD/<Client>-<YYMMDD>-<Location>-<Recorder>-<Card>-<SoundInitials>/` (e.g. `ABC-260101-Town-F6-C01-JD/...`)
  - `AUD/_stray_not_<Client>/` for off-date/stray files (never delete)
  - `PROXIES/`, `DAILIES/`, `EXPORTS/`
- **Resolve project naming:** `<Client>-<NNN>-<ProjectName>` (omit `-v1` from the project name; put `-v1`/`-v2` on timelines inside).
- **3-letter root bins:** `VID`, `AUD`, `MUS`, `GFX`, `SFX`, `VOX`, `SELECTS`, `TIMELINES`.

## 2. Audio Sync & Proxy Routing
- Prefer **recorder boom/lav on `OUT 1-2`** and camera scratch on `OUT 3-4` when a clip has linked recorder audio (confirm exact channel assignments at the Audio Sync Gate).

## 3. Metadata Logging (`Description`)
- Write `[Shoot] [Category] <summary> [<shot_codes>] | tags: <comma-separated tags>` into Resolve **`Description`** so standard Media Pool search matches without switching to Keywords mode. Also populate `Keywords` and `Comments`.
- Use stacked 10-clip contact-sheet pages (`ffmpeg` head/mid/tail) after a 3-clip pilot.

## 4. Rough-Cut & Block-ID Timelines
- **Dedicated shoot timeline (`<Shoot>-Cut-v1`):** Main chapter cut first, followed after a gap by `V2` text-ID'd **Opening Selects** and **Closing Selects** further down on the same timeline.
- **Master blocks timeline (`<Project>-Blocks-v1`):** `Text+` cards the editor can read, ID'ing every script phase. Markers are assistant bookkeeping, not the phase label.
