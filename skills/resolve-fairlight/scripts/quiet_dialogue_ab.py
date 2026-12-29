#!/usr/bin/env python3
"""Make A/B audition mixes that lift quiet dialogue in NAMED windows only and prove nothing else moved.

Method and sources: ../references/quiet-dialogue.md (read it first). Offline, ffmpeg + numpy. Writes nothing to Resolve.

Inputs are two stems bounced from the open timeline (see the reference, "Bounce the stems"): the voice stem (the
dialogue track alone) and the music stem (every other track). Their sum must reproduce the approved mix (null test,
printed here when --reference is given). Each --window is a named frame range of ONE dialogue clip.

  python3 quiet_dialogue_ab.py --voice voice.wav --music music.wav --out /abs/dir \
      --window line1:100:160 --window line2:250:290 [--reference mix.wav] [--fps 23.976] [--variants soft,medium,strong]

Per variant it writes <out>/<variant>.wav (full length) and prints, per window: voice-minus-music loudness gap (LU),
mix LUFS and true peak, plus a check that every sample OUTSIDE the windows is identical to the original sum.
Use the venv with numpy + soundfile (the proxymity venv has both). Measurements do not replace listening: say not listened.
"""
import argparse, json, os, subprocess, sys, tempfile
import numpy as np
import soundfile as sf

# voice: presence bell (dB at 3.5 kHz), compressor ratio, net gain (dB); music: bell cuts at 3 kHz and 300 Hz (dB),
# broadband dip (dB) only while the window plays. Starting points from the cited sources, not verified on any project.
VARIANTS = {
    "soft":   dict(pres=2.0, ratio=2.0, vgain=0.0, cut3k=-2.0, cut300=-1.0, dip=-1.0),
    "medium": dict(pres=3.0, ratio=2.5, vgain=1.0, cut3k=-3.0, cut300=-2.0, dip=-2.0),
    "strong": dict(pres=3.0, ratio=3.0, vgain=2.0, cut3k=-4.0, cut300=-2.0, dip=-3.0),
}


def ff(seg, sr, af):
    """Run an ffmpeg audio filter chain on a float array (n, ch); return an array of the same length."""
    with tempfile.TemporaryDirectory() as d:
        a, b = os.path.join(d, "a.wav"), os.path.join(d, "b.wav")
        sf.write(a, seg, sr, subtype="FLOAT")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a, "-af", af, "-c:a", "pcm_f32le", b], check=True)
        out, _ = sf.read(b, always_2d=True)
    if len(out) < len(seg):
        out = np.pad(out, ((0, len(seg) - len(out)), (0, 0)))
    return out[: len(seg)]


def ramp(n, s, e, sr, rin, rout):
    """Weight 0..1 over n samples: raised-cosine in over rin seconds before s, out over rout seconds after e."""
    w = np.zeros(n)
    a, b = max(0, s - int(rin * sr)), min(n, e + int(rout * sr))
    w[s:e] = 1.0
    if s - a > 0:
        w[a:s] = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, s - a, endpoint=False))
    if b - e > 0:
        w[e:b] = 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, b - e, endpoint=False))
    return w[:, None]


def lufs_tp(x, sr):
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "x.wav")
        sf.write(p, x, sr, subtype="FLOAT")
        r = subprocess.run(["ffmpeg", "-nostats", "-hide_banner", "-i", p, "-af", "ebur128=peak=true", "-f", "null", "-"],
                           capture_output=True, text=True, encoding="utf-8").stderr
    i = tp = None
    on = False
    for line in r.splitlines():
        if "Integrated loudness" in line: on = True
        if on and line.strip().startswith("I:"): i = float(line.split()[1])
        if on and line.strip().startswith("Peak:"): tp = float(line.split()[1])
    return i, tp


def process(v, m, sr, wins, p):
    v2, m2 = v.copy(), m.copy()
    pad = int(0.6 * sr)
    for name, s, e in wins:
        a, b = max(0, s - pad), min(len(v), e + pad)
        vf = (f"highpass=f=80,equalizer=f=3500:t=q:w=0.8:g={p['pres']},deesser=i=0.3:m=0.5:f=0.5,"
              f"acompressor=threshold=-26dB:ratio={p['ratio']}:attack=8:release=120:makeup=1")
        pv = ff(v[a:b], sr, vf)
        # the EQ and compressor change the level: put it back to the clip's own loudness, then add the variant's net gain
        before, _ = lufs_tp(v[s:e], sr); after, _ = lufs_tp(pv[s - a:e - a], sr)
        pv = pv * 10 ** ((before - after + p["vgain"]) / 20)
        w = ramp(len(v), s, e, sr, 0.02, 0.02)[a:b]
        v2[a:b] = v[a:b] + w * (pv - v[a:b])
        mf = (f"equalizer=f=3000:t=q:w=0.7:g={p['cut3k']},equalizer=f=300:t=q:w=0.7:g={p['cut300']},"
              f"volume={p['dip']}dB")
        pm = ff(m[a:b], sr, mf)
        wm = ramp(len(m), s, e, sr, 0.15, 0.25)[a:b]
        m2[a:b] = m[a:b] + wm * (pm - m[a:b])
    return v2, m2


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--voice", required=True); ap.add_argument("--music", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--window", action="append", required=True, help="name:startFrame:endFrame (timeline-relative)")
    ap.add_argument("--fps", type=float, default=23.976); ap.add_argument("--reference")
    ap.add_argument("--variants", default="soft,medium,strong")
    a = ap.parse_args()
    v, sr = sf.read(a.voice, always_2d=True); m, sr2 = sf.read(a.music, always_2d=True)
    assert sr == sr2, "sample rates differ"
    n = min(len(v), len(m)); v, m = v[:n], m[:n]
    wins = []
    for w in a.window:
        nm, s, e = w.split(":"); wins.append((nm, int(int(s) / a.fps * sr), int(int(e) / a.fps * sr)))
    os.makedirs(a.out, exist_ok=True)
    orig = v + m
    if a.reference:
        r, _ = sf.read(a.reference, always_2d=True); k = min(n, len(r))
        res = orig[:k] - r[:k]
        print("NULL TEST (stems vs approved mix): residual %.1f dB rms, peak %.5f" % (20 * np.log10(np.sqrt(np.mean(res ** 2)) + 1e-12), np.abs(res).max()))
    outside = np.ones(n, bool)
    for _, s, e in wins:
        outside[max(0, s - int(0.8 * sr)):min(n, e + int(1.0 * sr))] = False
    report = {}
    sf.write(os.path.join(a.out, "original.wav"), orig, sr, subtype="PCM_24")
    for vn in a.variants.split(","):
        v2, m2 = process(v, m, sr, wins, VARIANTS[vn])
        mix = v2 + m2
        sf.write(os.path.join(a.out, vn + ".wav"), mix, sr, subtype="PCM_24")
        rep = {"outside_windows_max_diff": float(np.abs(mix[outside] - orig[outside]).max())}
        for nm, s, e in wins:
            vl, _ = lufs_tp(v2[s:e], sr); ml, _ = lufs_tp(m2[s:e], sr); ol, _ = lufs_tp(orig[s:e], sr)
            ov, _ = lufs_tp(v[s:e], sr); om, _ = lufs_tp(m[s:e], sr)
            xl, tp = lufs_tp(mix[s:e], sr)
            rep[nm] = {"voice_minus_music_LU": round(vl - ml, 1), "original_voice_minus_music_LU": round(ov - om, 1),
                       "mix_LUFS": xl, "original_mix_LUFS": ol, "mix_true_peak_dBTP": tp}
        report[vn] = rep
    whole = lufs_tp(orig, sr)
    print(json.dumps({"windows": [(n_, round(s / sr * a.fps), round(e / sr * a.fps)) for n_, s, e in wins],
                      "original_whole_mix_LUFS_TP": whole, "variants": report}, indent=1))


if __name__ == "__main__":
    sys.exit(main())
