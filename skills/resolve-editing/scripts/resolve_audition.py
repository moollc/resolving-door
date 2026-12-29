#!/usr/bin/env python3
"""Psychoacoustic and acoustic translation auditor for DaVinci Resolve (read-only).

Measures the open timeline's audio from the SOURCE FILES plus each clip's volume setting. It never changes the
project and nothing is listened to. Checks:
1. Stereo phase correlation per source file (first 30 s): will it lose level in mono (phone, social, mono TV)?
2. Clicks: clips with no fade whose first or last 32 samples are not near silence (a hazard, not a proven click).
3. Speech against music (STOI): how much the music under a dialogue line hurts intelligibility. No threshold.
4. Phone speaker translation (DMR): dialogue-to-music power ratio through a 350 Hz - 4.2 kHz band-pass.
   Only this check raises a speech flag (DMR below -3 dB).

Dialogue lines with no music under them are reported as NOT TESTED. Clips that cannot be read (disabled, offline,
generators, nested clips, lines shorter than 0.5 s) are listed under "skipped" with the reason.
Not measured: loudness, true peak, noise, hum, clipping, sync, fades, track volume, automation, EQ, dynamics, buses.

Part of the Resolve editorial suite [CRED-1].
Uses PySTOI (Apache 2.0) by Manuel Pariente.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np
import scipy.signal
import soundfile as sf

try:
    import pystoi
    HAS_PYSTOI = True
except ImportError:
    HAS_PYSTOI = False

from resolve_lib import (
    frames_to_tc,
    get_resolve,
    require_open,
)

STOI_SAMPLE_RATE = 16000
PHONE_LOW_HZ = 350.0
PHONE_HIGH_HZ = 4200.0
MIN_CUE_SEC = 0.5          # dialogue lines and music overlaps shorter than this are not measured
PHASE_MAX_SEC = 30.0       # phase is read from the start of the file, at most this long
DMR_LINE_DB = -3.0         # phone check: dialogue this far under the music or worse raises a warning
CLICK_PEAK_WARN = 0.05     # boundary peak (fraction of full scale) that raises a warning
CLICK_PEAK_CRITICAL = 0.20

NOT_MEASURED = [
    "Loudness and true peak are not measured.",
    "Measured from the source files and clip volume. Fades, track volume, automation, EQ, dynamics and buses are ignored.",
    "Retimed (speed-changed) clips are read at normal speed.",
    "Noise, hum, clipping, level differences between speakers, sync and gaps are not checked.",
    "Click flags are hazards at cuts with no fade, not proven clicks. Neighbouring clips and crossfades are not considered.",
    "Nothing is listened to.",
]


@dataclass
class CueAuditionResult:
    track: int
    clip_name: str
    record_tc: str
    start_frame: int
    end_frame: int
    end_tc: str = ""
    dialogue_sec: float = 0.0
    stoi_score: Optional[float] = None
    phone_stoi: Optional[float] = None
    dmr_db: Optional[float] = None
    needs_db: Optional[float] = None       # dB of extra dialogue or less music needed to reach the -3 dB line
    music_track: Optional[int] = None      # first music track found under the line
    music_clips: List[str] = field(default_factory=list)
    overlap_sec: float = 0.0               # seconds of the line that have music under them
    status: str = "NOT TESTED"             # PASS, WARN or NOT TESTED
    notes: List[str] = field(default_factory=list)


@dataclass
class PhaseResult:
    track: int                             # track of the first clip that uses this file
    clip_name: str
    correlation: float
    status: str                            # PASS, WARN, CRITICAL or INFO
    rating: str
    channels: int = 2
    file_seconds: float = 0.0
    measured_seconds: float = 0.0
    truncated: bool = False
    path: str = ""
    used_on: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class ClickResult:
    track: int
    clip_name: str
    record_tc: str
    boundary: str
    amplitude: float
    status: str
    frame: int = 0
    peak_pct: float = 0.0


FFMPEG = shutil.which("ffmpeg") or next((p for p in ("/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg") if os.path.exists(p)), None)
FFPROBE = shutil.which("ffprobe") or next((p for p in ("/opt/homebrew/bin/ffprobe", "/usr/local/bin/ffprobe") if os.path.exists(p)), None)
# Camera raw formats whose audio only Resolve itself can read.
RAW_FORMATS = {".r3d": "RED R3D", ".braw": "Blackmagic RAW", ".ari": "ARRI RAW", ".arx": "ARRI RAW", ".crm": "Canon Cinema RAW"}


class _Info:
    def __init__(self, samplerate: int, channels: int, frames: int):
        self.samplerate, self.channels, self.frames = samplerate, channels, frames


_INFO: Dict[str, Tuple[Optional[_Info], str]] = {}   # path -> (info, "soundfile" | "ffmpeg")


def audio_info(path: str) -> _Info:
    """Sample rate, channels and length. soundfile first; ffprobe for containers soundfile cannot open (MP4, MOV, MXF...).
    Raises if neither can read the file."""
    if path in _INFO and _INFO[path][0] is not None:
        return _INFO[path][0]
    try:
        i = sf.info(path)
        res, via = _Info(i.samplerate, i.channels, i.frames), "soundfile"
    except Exception:
        res, via = None, "ffmpeg"
        if FFPROBE:
            try:
                out = subprocess.run([FFPROBE, "-v", "error", "-select_streams", "a:0", "-show_entries",
                                      "stream=channels,sample_rate,duration", "-of", "json", path],
                                     capture_output=True, text=True, encoding="utf-8", timeout=30).stdout
                st = (json.loads(out).get("streams") or [None])[0]
                if st and st.get("duration") not in (None, "N/A"):
                    sr = int(st["sample_rate"])
                    res = _Info(sr, int(st["channels"]), int(float(st["duration"]) * sr))
            except Exception:
                res = None
    _INFO[path] = (res, via)
    if res is None:
        raise RuntimeError("audio not readable: " + path)
    return res


def read_audio(path: str, start: int = 0, stop: Optional[int] = None):
    """Like soundfile.read(path, start, stop) -> (data, samplerate); falls back to ffmpeg for files soundfile cannot open."""
    info = audio_info(path)
    if _INFO[path][1] == "soundfile":
        return sf.read(path, start=start, stop=stop)
    if not FFMPEG:
        raise RuntimeError("ffmpeg not found")
    sr, ch = info.samplerate, info.channels
    cmd = [FFMPEG, "-v", "error", "-nostdin", "-ss", "%.6f" % (start / float(sr))]
    if stop is not None:
        cmd += ["-t", "%.6f" % ((stop - start) / float(sr))]
    cmd += ["-i", path, "-map", "0:a:0", "-f", "f32le", "-acodec", "pcm_f32le", "-"]
    raw = subprocess.run(cmd, capture_output=True, timeout=120).stdout
    data = np.frombuffer(raw, dtype="<f4").astype(np.float64)
    n = data.size // ch
    if n == 0:
        raise RuntimeError("ffmpeg returned no audio")
    data = data[:n * ch]
    return (data.reshape(n, ch) if ch > 1 else data), sr


def _unreadable_reason(path: str) -> str:
    ext = os.path.splitext(path)[1].lower()
    if ext in RAW_FORMATS:
        return "%s audio cannot be read outside Resolve" % RAW_FORMATS[ext]
    return "audio could not be read (format not supported)" + ("" if FFMPEG else "; ffmpeg not found")


def load_audio_slice(
    file_path: str,
    left_offset: int,
    dur_frames: int,
    fps: float,
    gain_db: float = 0.0,
    target_sr: int = STOI_SAMPLE_RATE,
) -> Optional[np.ndarray]:
    """Read a specific clip frame range from disk, apply gain, resample to target_sr mono."""
    if not os.path.exists(file_path):
        return None

    try:
        info = audio_info(file_path)
    except Exception:
        return None

    sr = info.samplerate
    start_sample = max(0, int(round((left_offset / fps) * sr)))
    total_samples = int(round((dur_frames / fps) * sr))

    if start_sample >= info.frames:
        return None

    samples_to_read = min(total_samples, info.frames - start_sample)
    if samples_to_read <= 0:
        return None

    try:
        data, _ = read_audio(file_path, start=start_sample, stop=start_sample + samples_to_read)
    except Exception:
        return None

    if data.ndim == 2:
        mono = np.mean(data, axis=1)
    else:
        mono = data

    # Apply volume gain
    if gain_db != 0.0:
        mono = mono * (10.0 ** (gain_db / 20.0))

    # Resample to target_sr if needed
    if sr != target_sr:
        mono = scipy.signal.resample_poly(mono, target_sr, sr)

    return mono


def phone_speaker_filter(audio: np.ndarray, sr: int = STOI_SAMPLE_RATE) -> np.ndarray:
    """Apply an acoustic model of a smartphone micro-transducer (350Hz-4.2kHz bandpass)."""
    nyq = sr / 2.0
    low = PHONE_LOW_HZ / nyq
    high = PHONE_HIGH_HZ / nyq
    b, a = scipy.signal.butter(4, [low, high], btype="bandpass")
    return scipy.signal.lfilter(b, a, audio)


def analyze_phase_file(file_path: str, max_duration_sec: float = PHASE_MAX_SEC) -> Optional[Dict[str, Any]]:
    """Pearson correlation of channels 1 and 2 over the first max_duration_sec of the file (-1.0 to +1.0).
    Returns None if the file cannot be read. Mono files count as +1.0."""
    if not os.path.exists(file_path):
        return None
    try:
        info = audio_info(file_path)
        sr = info.samplerate
        file_seconds = info.frames / float(sr) if sr else 0.0
        channels = info.channels
        if channels < 2:
            return {"correlation": 1.0, "channels": channels, "file_seconds": file_seconds,
                    "measured_seconds": file_seconds, "truncated": False}
        read_samples = min(info.frames, int(sr * max_duration_sec))
        data, _ = read_audio(file_path, start=0, stop=read_samples)
    except Exception:
        return None

    L = data[:, 0]
    R = data[:, 1]
    denom = np.sqrt(np.sum(L**2)) * np.sqrt(np.sum(R**2))
    corr = 1.0 if denom <= 1e-12 else float(np.sum(L * R) / denom)
    return {"correlation": corr, "channels": channels, "file_seconds": file_seconds,
            "measured_seconds": read_samples / float(sr), "truncated": info.frames > read_samples}


def analyze_phase_correlation(file_path: str, max_duration_sec: float = PHASE_MAX_SEC) -> Optional[float]:
    """Compatibility wrapper: just the correlation number."""
    info = analyze_phase_file(file_path, max_duration_sec)
    return None if info is None else info["correlation"]


def _parse_tracks(text: Optional[str]) -> Optional[List[int]]:
    if not text:
        return None
    return [int(x) for x in str(text).replace(" ", "").split(",") if x]


def _guess_tracks(tl, audio_tracks: int) -> Tuple[List[int], List[int], str]:
    """Dialogue and music audio tracks, guessed from track names. Falls back to A1-A2 / A4-A5 and says so."""
    dlg, mus = [], []
    for i in range(1, audio_tracks + 1):
        name = (tl.GetTrackName("audio", i) or "").lower()
        if any(k in name for k in ("dial", "voice", "vo", "interview", "speech", "lav", "boom")):
            dlg.append(i)
        elif any(k in name for k in ("music", "score", "cue", "bed", "song")):
            mus.append(i)
    if dlg or mus:
        src = "guessed from track names"
        if not dlg:
            dlg = [i for i in (1, 2) if i not in mus and i <= audio_tracks]
            src += "; no track is named dialogue, so A1-A2 ASSUMED for dialogue"
        if not mus:
            mus = [i for i in (4, 5) if i not in dlg and i <= audio_tracks]
            src += "; no track is named music, so A4-A5 ASSUMED for music"
        return dlg, mus, src
    return [1, 2], [4, 5], "ASSUMED (no track is named dialogue or music): A1-A2 dialogue, A4-A5 music. Pass --dialogue-tracks and --music-tracks"


def _enabled_item(it) -> bool:
    try:
        fn = getattr(it, "GetClipEnabled", None)
        if fn is None:
            return True
        v = fn()
        return True if v is None else bool(v)
    except Exception:
        return True


def _enabled_track(tl, idx: int) -> bool:
    try:
        v = tl.GetIsTrackEnabled("audio", idx)
        return True if v is None else bool(v)
    except Exception:
        return True


def _layout(tl, audio_tracks: int, dialogue_tracks, music_tracks):
    """Resolve the dialogue and music track lists. Returns (dialogue, music, source text)."""
    source = "given on the command line"
    if dialogue_tracks is None or music_tracks is None:
        g_dlg, g_mus, source = _guess_tracks(tl, audio_tracks)
        dialogue_tracks = dialogue_tracks if dialogue_tracks is not None else g_dlg
        music_tracks = music_tracks if music_tracks is not None else g_mus
    return list(dialogue_tracks), list(music_tracks), source


def _track_rows(tl, audio_tracks: int, dialogue_tracks, music_tracks) -> List[Dict[str, Any]]:
    rows = []
    for i in range(1, audio_tracks + 1):
        role = "dialogue" if i in dialogue_tracks else ("music" if i in music_tracks else "other")
        rows.append({"index": i, "name": tl.GetTrackName("audio", i) or "",
                     "clips": len(tl.GetItemListInTrack("audio", i) or []),
                     "enabled": _enabled_track(tl, i), "role": role})
    return rows


def inspect_timeline(timeline_name: Optional[str] = None, dialogue_tracks: Optional[List[int]] = None,
                     music_tracks: Optional[List[int]] = None) -> Dict[str, Any]:
    """Cheap, read-only look at the open timeline for a first screen: name, length, tracks and their roles.
    Reads no audio files."""
    if not timeline_name:
        timeline_name = get_resolve().GetProjectManager().GetCurrentProject().GetCurrentTimeline().GetName()
    r, proj, tl = require_open(timeline_name)
    fps = float(tl.GetSetting("timelineFrameRate") or 24.0)
    n = tl.GetTrackCount("audio")
    dlg, mus, source = _layout(tl, n, dialogue_tracks, music_tracks)
    return {
        "timeline": tl.GetName(),
        "fps": fps,
        "length_frames": int(tl.GetEndFrame() - tl.GetStartFrame()),
        "layout": {"dialogue_tracks": dlg, "music_tracks": mus, "source": source, "assumed": "ASSUMED" in source},
        "tracks": _track_rows(tl, n, dlg, mus),
    }


def run_audition(timeline_name: Optional[str] = None, dialogue_tracks: Optional[List[int]] = None,
                 music_tracks: Optional[List[int]] = None,
                 progress: Optional[Callable[[str, int, int, str], None]] = None) -> Dict[str, Any]:
    """Execute psychoacoustic and speaker translation analysis on the open timeline. Read-only.
    progress(stage, done, total, label) is called as work proceeds (stages: reading, phase, clicks, speech)."""

    def _p(stage: str, done: int, total: int, label: str = "") -> None:
        if progress:
            try:
                progress(stage, done, total, label)
            except Exception:
                pass

    if not timeline_name:
        timeline_name = get_resolve().GetProjectManager().GetCurrentProject().GetCurrentTimeline().GetName()
    r, proj, tl = require_open(timeline_name)

    fps = float(tl.GetSetting("timelineFrameRate") or 24.0)
    audio_tracks = tl.GetTrackCount("audio")
    dialogue_tracks, music_tracks, layout = _layout(tl, audio_tracks, dialogue_tracks, music_tracks)

    cues: List[CueAuditionResult] = []
    phases: List[PhaseResult] = []
    clicks: List[ClickResult] = []
    skipped: List[Dict[str, Any]] = []
    warnings: List[str] = []
    if "ASSUMED" in layout:
        warnings.append("Track roles were assumed: " + layout)
    if not HAS_PYSTOI:
        warnings.append("pystoi is not installed: STOI scores were not computed (DMR still is).")

    def _skip(track, name, tc, check, reason):
        skipped.append({"track": track, "clip_name": name, "record_tc": tc, "check": check, "reason": reason})

    # 0. List every audio clip and set aside the ones that cannot be measured.
    entries: List[Dict[str, Any]] = []
    total_clips = 0
    n_items = sum(len(tl.GetItemListInTrack("audio", t) or []) for t in range(1, audio_tracks + 1))
    for t in range(1, audio_tracks + 1):
        track_on = _enabled_track(tl, t)
        for it in (tl.GetItemListInTrack("audio", t) or []):
            total_clips += 1
            _p("reading", total_clips, n_items, it.GetName())
            name, tc = it.GetName(), frames_to_tc(it.GetStart(), fps)
            if not track_on:
                _skip(t, name, tc, "all", "track disabled")
                continue
            if not _enabled_item(it):
                _skip(t, name, tc, "all", "clip disabled")
                continue
            mpi = it.GetMediaPoolItem()
            if not mpi:
                _skip(t, name, tc, "all", "no media file (generator, nested or compound clip)")
                continue
            path = mpi.GetClipProperty("File Path")
            if not path or not os.path.exists(path):
                _skip(t, name, tc, "all", "media file missing (offline)")
                continue
            entries.append({"track": t, "item": it, "path": path})

    # 1. Phase, once per source file.
    uses: Dict[str, List[Dict[str, Any]]] = {}
    for e in entries:
        uses.setdefault(e["path"], []).append(e)
    files = list(uses.items())
    for n, (path, us) in enumerate(files, 1):
        _p("phase", n - 1, len(files), os.path.basename(path))
        first = us[0]
        info = analyze_phase_file(path)
        if info is None:
            _skip(first["track"], first["item"].GetName(), frames_to_tc(first["item"].GetStart(), fps), "phase",
                  _unreadable_reason(path))
            continue
        corr, ch = info["correlation"], info["channels"]
        on_dialogue = any(u["track"] in dialogue_tracks for u in us)
        if ch > 2:
            status, rating = "INFO", "Multichannel file: channels 1-2 may be separate microphones, not a stereo pair"
        elif corr >= 0.70:
            status, rating = "PASS", "Solid Mono Compatible"
        elif corr >= 0.30:
            status, rating = "PASS", "Wide Stereo (Safe)"
        elif on_dialogue and ch == 2:
            status, rating = "INFO", "Low on a dialogue track: the two channels may be separate microphones"
        elif corr >= 0.0:
            status, rating = "WARN", "Weak Mono Sum (Mild Cancelling)"
        else:
            status, rating = "CRITICAL", "PHASE CANCELLATION (Mono Drop)"
        phases.append(PhaseResult(
            track=first["track"], clip_name=first["item"].GetName(), correlation=corr, status=status, rating=rating,
            channels=ch, file_seconds=round(info["file_seconds"], 1), measured_seconds=round(info["measured_seconds"], 1),
            truncated=info["truncated"], path=path,
            used_on=[{"track": u["track"], "clip_name": u["item"].GetName(),
                      "record_tc": frames_to_tc(u["item"].GetStart(), fps)} for u in us],
        ))
    _p("phase", len(files), len(files), "")

    # 2. Clicks at clip boundaries that have no fade.
    for n, e in enumerate(entries, 1):
        _p("clicks", n - 1, len(entries), e["item"].GetName())
        it, t, path = e["item"], e["track"], e["path"]
        fades = it.GetFades() or {}
        fade_in = float(fades.get("FadeIn", 0.0))
        fade_out = float(fades.get("FadeOut", 0.0))
        left_off = it.GetLeftOffset()
        dur = it.GetDuration()
        try:
            sr = audio_info(path).samplerate
            for kind, faded, sample0, frame in (
                ("HEAD (No Fade)", fade_in, int((left_off / fps) * sr), it.GetStart()),
                ("TAIL (No Fade)", fade_out, int(((left_off + dur) / fps) * sr) - 32, it.GetEnd()),
            ):
                if faded != 0:
                    continue
                sample0 = max(0, sample0)
                data, _ = read_audio(path, start=sample0, stop=sample0 + 32)
                if data.size == 0:
                    continue
                peak = float(np.max(np.abs(data)))
                if peak > CLICK_PEAK_WARN:
                    clicks.append(ClickResult(
                        track=t, clip_name=it.GetName(), record_tc=frames_to_tc(frame, fps), boundary=kind,
                        amplitude=peak, status="WARN" if peak < CLICK_PEAK_CRITICAL else "CRITICAL",
                        frame=int(frame), peak_pct=round(peak * 100.0, 1)))
        except Exception:
            _skip(t, it.GetName(), frames_to_tc(it.GetStart(), fps), "clicks", _unreadable_reason(path))
    _p("clicks", len(entries), len(entries), "")

    # 3. Speech against the music under it, measured only where the music actually plays.
    music_entries = [e for e in entries if e["track"] in music_tracks]
    dialogue_entries = [e for e in entries if e["track"] in dialogue_tracks]
    sr16 = STOI_SAMPLE_RATE
    for n, e in enumerate(dialogue_entries, 1):
        it, d_idx = e["item"], e["track"]
        _p("speech", n - 1, len(dialogue_entries), it.GetName())
        it_start, it_end, dur = it.GetStart(), it.GetEnd(), it.GetDuration()
        rec_tc = frames_to_tc(it_start, fps)
        if dur / fps < MIN_CUE_SEC:
            _skip(d_idx, it.GetName(), rec_tc, "speech", "dialogue shorter than %.1f s" % MIN_CUE_SEC)
            continue
        diag_gain = float(it.GetProperty("AudioVolume") or 0.0)
        diag_audio = load_audio_slice(e["path"], it.GetLeftOffset(), dur, fps, gain_db=diag_gain, target_sr=sr16)
        if diag_audio is None or len(diag_audio) < int(sr16 * MIN_CUE_SEC):
            _skip(d_idx, it.GetName(), rec_tc, "speech", _unreadable_reason(e["path"]))
            continue

        cue = CueAuditionResult(track=d_idx, clip_name=it.GetName(), record_tc=rec_tc, start_frame=int(it_start),
                                end_frame=int(it_end), end_tc=frames_to_tc(it_end, fps), dialogue_sec=round(dur / fps, 2))

        # Lay every music clip that overlaps this line into one buffer, aligned to the dialogue's own timeline.
        n_d = len(diag_audio)
        music_buf = np.zeros(n_d)
        covered = np.zeros(n_d, dtype=bool)
        for m in music_entries:
            m_it = m["item"]
            m_start, m_end = m_it.GetStart(), m_it.GetEnd()
            ov_s, ov_e = max(it_start, m_start), min(it_end, m_end)
            if ov_e <= ov_s:
                continue
            m_slice = load_audio_slice(m["path"], m_it.GetLeftOffset() + (ov_s - m_start), ov_e - ov_s, fps,
                                       gain_db=float(m_it.GetProperty("AudioVolume") or 0.0), target_sr=sr16)
            if m_slice is None:
                continue
            i0 = int(round(((ov_s - it_start) / fps) * sr16))
            seg = m_slice[:max(0, min(len(m_slice), n_d - i0))]
            if len(seg) == 0:
                continue
            music_buf[i0:i0 + len(seg)] += seg
            covered[i0:i0 + len(seg)] = True
            cue.music_clips.append(m_it.GetName())
            if cue.music_track is None:
                cue.music_track = m["track"]

        cue.overlap_sec = round(float(covered.sum()) / sr16, 2)
        if covered.sum() < int(sr16 * MIN_CUE_SEC):
            cue.status = "NOT TESTED"
            cue.notes.append("No music under this line." if covered.sum() == 0 else
                             "Music under less than %.1f s of this line." % MIN_CUE_SEC)
            cues.append(cue)
            continue

        idx = np.flatnonzero(covered)
        lo, hi = int(idx[0]), int(idx[-1]) + 1
        clean_s, music_s = diag_audio[lo:hi], music_buf[lo:hi]
        if cue.overlap_sec < cue.dialogue_sec * 0.95:
            cue.notes.append("Measured where music plays: %.1f of %.1f s." % (cue.overlap_sec, cue.dialogue_sec))

        if HAS_PYSTOI:
            try:
                cue.stoi_score = float(pystoi.stoi(clean_s, clean_s + music_s, sr16, extended=False))
            except Exception:
                pass
        try:
            phone_clean = phone_speaker_filter(clean_s, sr16)
            phone_music = phone_speaker_filter(music_s, sr16)
            if HAS_PYSTOI:
                try:
                    cue.phone_stoi = float(pystoi.stoi(phone_clean, phone_clean + phone_music, sr16, extended=False))
                except Exception:
                    pass
            d_pwr = float(np.mean(phone_clean**2))
            m_pwr = float(np.mean(phone_music**2))
            cue.dmr_db = 10.0 * math.log10((d_pwr + 1e-12) / (m_pwr + 1e-12))
            if cue.dmr_db < DMR_LINE_DB:
                cue.status = "WARN"
                cue.needs_db = round(DMR_LINE_DB - cue.dmr_db, 1)
                cue.notes.append("Music masks speech on a phone (DMR %+.1f dB). About %.1f dB more dialogue or less "
                                 "music reaches the %+.0f dB line." % (cue.dmr_db, cue.needs_db, DMR_LINE_DB))
            else:
                cue.status = "PASS"
        except Exception:
            cue.status = "NOT TESTED"
            cue.notes.append("Measurement failed.")
        cues.append(cue)
    _p("speech", len(dialogue_entries), len(dialogue_entries), "")

    cues.sort(key=lambda c: c.start_frame)
    clicks.sort(key=lambda c: c.frame)
    tested = [c for c in cues if c.status != "NOT TESTED"]
    counts = {
        "audio_clips": total_clips,
        "measured_clips": len(entries),
        "skipped": len(skipped),
        "dialogue_lines": len(dialogue_entries),
        "dialogue_tested": len(tested),
        "dialogue_not_tested": len([c for c in cues if c.status == "NOT TESTED"]),
        "phase_files": len(phases),
        "phase_critical": sum(1 for p in phases if p.status == "CRITICAL"),
        "phase_warn": sum(1 for p in phases if p.status == "WARN"),
        "phase_info": sum(1 for p in phases if p.status == "INFO"),
        "click_critical": sum(1 for c in clicks if c.status == "CRITICAL"),
        "click_warn": sum(1 for c in clicks if c.status == "WARN"),
        "phone_warn": sum(1 for c in cues if c.status == "WARN"),
    }

    return {
        "timeline": tl.GetName(),
        "fps": fps,
        "layout": {"dialogue_tracks": dialogue_tracks, "music_tracks": music_tracks, "source": layout,
                   "assumed": "ASSUMED" in layout},
        "tracks": _track_rows(tl, audio_tracks, dialogue_tracks, music_tracks),
        "counts": counts,
        "phases": [p.__dict__ for p in phases],
        "clicks": [c.__dict__ for c in clicks],
        "cues": [c.__dict__ for c in cues],
        "skipped": skipped,
        "warnings": warnings,
        "not_measured": NOT_MEASURED,
    }


def _tr(tracks: List[int]) -> str:
    return ", ".join("A%d" % t for t in tracks) or "none"


def main():
    parser = argparse.ArgumentParser(
        description="Psychoacoustic & speaker translation audition auditor for DaVinci Resolve (read-only)."
    )
    parser.add_argument("--timeline", help="Timeline name (must be the currently open timeline).")
    parser.add_argument("--json", action="store_true", help="Output results in JSON format.")
    parser.add_argument("--text-file", help="Also write the formatted text report to this file (one analysis run gives both).")
    parser.add_argument("--dialogue-tracks", help="Audio track numbers holding dialogue, e.g. 1,2 (default: guessed from track names).")
    parser.add_argument("--music-tracks", help="Audio track numbers holding music, e.g. 4,5 (default: guessed from track names).")
    parser.add_argument("--tracks", action="store_true", help="Print the timeline, its audio tracks and their roles as JSON, then stop. Reads no audio files.")
    parser.add_argument("--progress", action="store_true", help="Print 'PROGRESS|stage|done|total|label' lines to stderr while running.")
    args = parser.parse_args()
    dlg, mus = _parse_tracks(args.dialogue_tracks), _parse_tracks(args.music_tracks)

    if args.tracks:
        print(json.dumps(inspect_timeline(args.timeline, dlg, mus), indent=2))
        return

    def _progress(stage, done, total, label):
        print("PROGRESS|%s|%d|%d|%s" % (stage, done, total, label), file=sys.stderr, flush=True)

    results = run_audition(args.timeline, dlg, mus, progress=_progress if args.progress else None)

    if args.text_file:
        Path(args.text_file).write_text(render_text(results), encoding="utf-8")
    if args.json:
        print(json.dumps(results, indent=2))
        return
    _print_report(results)


def render_text(results):
    import contextlib, io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        _print_report(results)
    return buf.getvalue()


def _print_report(results):
    rule = "-" * 78
    cnt = results["counts"]
    print("\n" + "=" * 78)
    print(f" AUDIO QC (read-only): {results['timeline']}")
    print("=" * 78)
    lay = results["layout"]
    print(f" Dialogue tracks {_tr(lay['dialogue_tracks'])}, music tracks {_tr(lay['music_tracks'])}: {lay['source']}")
    print(f" {cnt['audio_clips']} audio clips: {cnt['measured_clips']} measured, {cnt['skipped']} skipped or partly skipped.")
    print(f" Dialogue lines: {cnt['dialogue_tested']} tested against music, {cnt['dialogue_not_tested']} not tested.")
    for w in results.get("warnings", []):
        print(f" NOTE: {w}")

    print("\n[1] STEREO PHASE AND MONO COMPATIBILITY (per source file, first 30 s)")
    print(rule)
    print(f"{'Tr':<4} {'Clip':<30} {'Corr':<8} {'Uses':<5} {'Status':<9} Rating")
    print(rule)
    for p in results["phases"]:
        print(f"A{p['track']:<3} {p['clip_name'][:28]:<30} {p['correlation']:+6.3f}  {len(p['used_on']):<5} {p['status']:<9} {p['rating']}")
        if p.get("truncated"):
            print(f"     └─ Only the first {p['measured_seconds']:.0f} s of a {p['file_seconds']:.0f} s file was read.")
    if not results["phases"]:
        print("  No audio files could be checked.")

    print("\n[2] CLICK HAZARDS (cuts with no fade where the signal is not near silence)")
    print(rule)
    if not results["clicks"]:
        print("  No click hazards found at cuts with no fade.")
    else:
        print(f"{'Tr':<4} {'Record TC':<13} {'Boundary':<16} {'Peak':<8} {'Status':<9} Clip")
        print(rule)
        for c in results["clicks"]:
            print(f"A{c['track']:<3} {c['record_tc']:<13} {c['boundary']:<16} {c['peak_pct']:>5.1f}%  {c['status']:<9} {c['clip_name'][:28]}")

    print("\n[3] SPEECH AGAINST MUSIC, AND PHONE SPEAKER TRANSLATION")
    print(rule)
    tested = [c for c in results["cues"] if c["status"] != "NOT TESTED"]
    untested = [c for c in results["cues"] if c["status"] == "NOT TESTED"]
    if tested:
        print(f"{'Tr':<4} {'Record TC':<13} {'STOI':<7} {'Phone STOI':<11} {'DMR':<10} {'Status':<7} Music under it")
        print(rule)
    for c in tested:
        s_str = f"{c['stoi_score']:.3f}" if c['stoi_score'] is not None else "n/a"
        p_str = f"{c['phone_stoi']:.3f}" if c['phone_stoi'] is not None else "n/a"
        d_str = f"{c['dmr_db']:+.1f} dB" if c['dmr_db'] is not None else "n/a"
        print(f"A{c['track']:<3} {c['record_tc']:<13} {s_str:<7} {p_str:<11} {d_str:<10} {c['status']:<7} {', '.join(c['music_clips'])[:30]}")
        for n in c["notes"]:
            print(f"     └─ {n}")
    if not tested:
        print("  No dialogue line had music under it, so nothing was tested here.")
    print("  STOI has no pass/fail line; only the phone check (DMR below %+.0f dB) raises a warning." % DMR_LINE_DB)
    if untested:
        print(f"\n  NOT TESTED ({len(untested)} dialogue lines):")
        for c in untested:
            print(f"    A{c['track']} {c['record_tc']}  {c['clip_name'][:30]}  - {'; '.join(c['notes'])}")

    if results["skipped"]:
        print("\n[4] SKIPPED (not measured)")
        print(rule)
        for s in results["skipped"]:
            what = "all checks" if s["check"] == "all" else s["check"] + " check"
            print(f"A{s['track']:<3} {s['record_tc']:<13} {s['clip_name'][:30]:<30} {what}: {s['reason']}")

    print("\nNOT MEASURED")
    for line in results["not_measured"]:
        print("  - " + line)
    print("\n" + "=" * 78)
    print(" AUDIT COMPLETE. Measured from the files; nothing was listened to. The timeline was not changed.")
    print("=" * 78 + "\n")


if __name__ == "__main__":
    main()
