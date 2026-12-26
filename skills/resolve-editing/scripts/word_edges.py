#!/usr/bin/env python3
"""Check every dialogue cut against the waveform and look for false starts. Read-only.

  @PYTHON@ word_edges.py check "<timeline>" --out /abs/sheet.png [--track 1] [--from F] [--to F] [--words]
  @PYTHON@ word_edges.py joins "<timeline>" [--track 1] [--from F] [--to F]
  @PYTHON@ word_edges.py zoom /abs/file.wav SECONDS --out /abs/zoom.png [--width 0.5] [--fps 24]

check  per cut on an audio track (the timeline need not be open; --from/--to are frames from the timeline start):
         IN/OUT IN SOUND   the cut lands inside a word, a trailing "s" or a breath; prints the nearest quiet frame each way
         FADE ON SOUND     the fade covers the first or last sound; shorten it or move the edit
         FALSE START?      a short burst, then a pause, right after the in point: read what it says before keeping it
         PAUSE INSIDE      silence of 0.35 s or more within the bite
       --words also transcribes: the opening from several start points and the whole bite twice, plain and with a hint
         that keeps stumbles in. Prints STUMBLE? for fillers, broken words, repeats and lead-ins ("alright, so").
         The hint can invent an "um": confirm each one with zoom before cutting.
joins  per join: room tone on each side as played, quiet handles and STRAIGHT CUT or CROSSFADE with a length. Also DIP when
       fades on the timeline leave a hole in the room tone. TIGHT and BACKGROUND CHANGES mark joins that can jump even when
       the loudness matches. Suggestions to judge by ear, nothing is changed.
zoom   waveform with a line on every frame, plus the 10 ms levels, to pick the exact frame.
Flags are prompts to look at the sheet, not verdicts. Exit 1 when a cut lands in sound. It cannot hear the result.
"""
import argparse, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np
SR = 48000; H = 480  # 10 ms


def load(path, a, b, ch=None):
    a0 = max(a, 0)
    f = ["-af", f"pan=mono|c0=c{ch}"] if ch is not None else ["-ac", "1"]
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{a0:.4f}", "-t", f"{b - a0:.4f}", "-i", path, "-map", "0:a:0", *f, "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    if r.returncode or not r.stdout: sys.exit(f"FAIL cannot read {path}: {r.stderr.decode()[:200]}")
    x = np.frombuffer(r.stdout, np.float32); n = int(round((b - a) * SR)); lead = int(round((a0 - a) * SR))
    y = np.zeros(n, np.float32); x = x[:n - lead]; y[lead:lead + len(x)] = x
    return y


def env(x):
    k = len(x) // H; p = (x[:k * H].reshape(k, H) ** 2).mean(1)
    return 10 * np.log10(np.convolve(p, np.ones(3) / 3, "same") + 1e-12)


def loud(e):  # True where there is sound, judged from this window's own floor and speech level
    fl, sp = np.percentile(e, 10), np.percentile(e, 95)
    return e > max(fl + 7, sp - 24), fl


def runs(m, join, least):  # sounds as [start, end) in 10 ms steps, pauses shorter than join are bridged
    out = []
    for i in np.flatnonzero(m):
        if out and i - out[-1][1] < join: out[-1][1] = i + 1
        else: out.append([i, i + 1])
    return [r for r in out if r[1] - r[0] >= least]


def quiet_frames(m, w, t, fps):  # nearest frame boundary with 20 ms of quiet on both sides, before and after t
    f0 = round(t * fps); res = []
    for step in (-1, 1):
        hit = None
        for d in range(1, int(w * fps) - 1):
            i = int(round(((f0 + step * d) / fps - t + w) * 100))
            if 2 <= i < len(m) - 2 and not m[i - 2:i + 2].any(): hit = step * d; break
        res.append("none near" if hit is None else f"{hit:+d} fr ({(f0 + hit) / fps:.3f}s)")
    return "quiet at " + " or ".join(res)


HINT = "Um, so the- the c- the community group, uh, I- I mean, we- we went, um, and and then."


def stumbles(words):  # words = [(text, start, end)]
    out = []; prev = ""
    for n, (t, b, e) in enumerate(words):
        k = re.sub(r"[^a-z0-9']", "", t.lower()); why = None
        if k in ("um", "uh", "erm", "ah", "eh", "mm", "hmm"): why = "filler"
        elif t.rstrip(",. ").endswith(("-", "\u2014", "\u2026")): why = "broken off"
        elif k and k == prev: why = "repeat"
        elif n < 3 and k in ("alright", "okay", "ok", "well", "yeah", "right"): why = "lead-in"
        if why: out.append(f"{why} '{t.strip()}' {b:.2f}s")
        prev = k or prev
    return out


def plot(ax, x, t, w, fps, title, grid):
    T = t - w + np.arange(len(x)) / SR; ax.plot(T, x, lw=.5); m = max(np.abs(x).max(), .005); ax.set_ylim(-m, m); ax.set_xlim(t - w, t + w)
    if grid:
        for f in range(int((t - w) * fps), int((t + w) * fps) + 2): ax.axvline(f / fps, c="0.8", lw=.6)
    ax.axvline(t, c="r"); ax.set_title(title, fontsize=9, loc="left"); ax.tick_params(labelsize=7)


BANDS = [(60, 200), (200, 600), (600, 1500), (1500, 4000)]


def joins(cuts, tl, a, S, fps):
    X = [(x.GetStart() - S, x.GetEnd() - S, x.GetName()) for x in tl.GetItemListInTrack("audio", a.track) if x.GetType() == "transition"]
    def side(q, end):
        t = q[4] if end else q[3]; e = env(load(q[2], t - 1, t + 1, a.channel)); m, _ = loud(e); lev = e[~m] + q[6]
        first = lambda z: int(np.argmax(z)) * 10 if z.any() else 1000
        back, fwd = first(m[:100][::-1]), first(m[100:])
        c = 100; near = range(c - 60, c) if end else range(c, c + 60); y = load(q[2], t - 1, t + 1, a.channel) * 10 ** (q[6] / 20); tone = []
        for j in near:  # colour of the background within 0.6 s on the played side, sounds skipped
            if m[max(j - 2, 0):j + 3].any(): continue
            z = y[max(j * H - 1200, 0):j * H + 1200]; P = np.abs(np.fft.rfft(z * np.hanning(len(z)))) ** 2 / len(z) ** 2; hz = np.fft.rfftfreq(len(z), 1 / SR)
            tone.append([10 * np.log10(P[(hz >= lo) & (hz < hi)].sum() + 1e-12) for lo, hi in BANDS])
        return float(np.median(lev)), (fwd if end else back), (back if end else fwd), (np.median(tone, 0) if len(tone) >= 5 else None)
    for u, v in zip(cuts, cuts[1:]):
        if u[0] + round((u[4] - u[3]) * fps) != v[0]: print(f"@{v[0]} gap before this clip, not a join"); continue
        (ra, ha, ia, ta), (rb, hb, ib, tb) = side(u, True), side(v, False); step = rb - ra; same = u[2] == v[2]
        have = [f"{x[2]} {x[1] - x[0]} fr" for x in X if x[0] <= v[0] <= x[1]]; fo, fi = u[5].get("FadeOut", 0), v[5].get("FadeIn", 0)
        n = int(min(ha, hb) / 1000 * fps) * 2  # centred crossfade that stays inside the quiet handles
        if same and abs(step) < 4: say = "STRAIGHT CUT, same room"
        elif n >= 2: say = f"CROSSFADE {min(n, 6)} fr"
        else: say = "CROSSFADE 2 fr or straight cut, almost no quiet handle: listen"
        warn = []
        if ia + ib < 120 and (ha < 60 or hb < 60): warn.append(f"TIGHT, only {ia}+{ib} ms between sounds and words run on past the cut: the voice may stop dead, join inside a matching word or leave a breath")
        if ta is not None and tb is not None:
            k = int(np.argmax(np.abs(tb - ta)))
            if abs(tb[k] - ta[k]) >= 7: warn.append(f"BACKGROUND CHANGES at {BANDS[k][0]}-{BANDS[k][1]} Hz by {tb[k] - ta[k]:+.0f} dB: crossfade or lay room tone under the join")
        if warn and say.startswith("STRAIGHT"): say = "NOT a plain straight cut"
        print(f"@{v[0]} {u[1][:8]} > {v[1][:8]} room {ra:.0f} > {rb:.0f} dB (step {step:+.0f}), handles {ha}/{hb} ms: {say}. Now: {', '.join(have) or 'straight cut'}" + (f"; DIP from fades {fo:g}/{fi:g}" if fo or fi else "") + "".join("\n     " + w for w in warn))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = p.add_subparsers(dest="cmd", required=True)
    c = s.add_parser("check"); c.add_argument("timeline"); c.add_argument("--track", type=int, default=1); c.add_argument("--from", dest="a", type=int, default=0); c.add_argument("--to", dest="b", type=int, default=10**9)
    c.add_argument("--words", action="store_true"); c.add_argument("--out", required=True); c.add_argument("--channel", type=int, help="0-based source channel (default: mix)")
    c = s.add_parser("joins"); c.add_argument("timeline"); c.add_argument("--track", type=int, default=1); c.add_argument("--from", dest="a", type=int, default=0); c.add_argument("--to", dest="b", type=int, default=10**9); c.add_argument("--channel", type=int)
    z = s.add_parser("zoom"); z.add_argument("file"); z.add_argument("time", type=float); z.add_argument("--width", type=float, default=.5); z.add_argument("--fps", type=float, default=24); z.add_argument("--out", required=True); z.add_argument("--channel", type=int)
    a = p.parse_args()
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    if a.cmd == "zoom":
        x = load(a.file, a.time - a.width, a.time + a.width, a.channel); fig, ax = plt.subplots(figsize=(18, 5)); plot(ax, x, a.time, a.width, a.fps, f"{os.path.basename(a.file)} @ {a.time}s, grey = frames", True)
        plt.tight_layout(); plt.savefig(a.out, dpi=80); e = env(x)
        print("time s: level dB (10 ms)"); print("  ".join(f"{a.time - a.width + i / 100:.2f}:{v:.0f}" for i, v in enumerate(e))); print("wrote", a.out); return
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "../../resolve-core/scripts"))
    from resolve_util import connect, timeline_by_name
    r, pm, pr = connect(); tl = timeline_by_name(pr, a.timeline)
    if not tl: sys.exit("STOP no timeline named " + a.timeline)
    S = tl.GetStartFrame(); fps = float(tl.GetSetting("timelineFrameRate")); cuts = []
    for it in tl.GetItemListInTrack("audio", a.track):
        st = it.GetStart() - S
        if it.GetType() == "transition" or not a.a <= st < a.b: continue
        m = it.GetMediaPoolItem(); path = m and m.GetClipProperty("File Path")
        if not path: print(f"@{st} {it.GetName()}: SKIPPED, no source file (compound, nested or generated)"); continue
        sf = float(m.GetClipProperty("FPS") or fps); i = it.GetSourceStartFrame() / sf
        cuts.append((st, it.GetName(), path, i, i + it.GetDuration() / fps, it.GetFades() or {}, it.GetProperty("AudioVolume") or 0))
    if not cuts: sys.exit("STOP nothing to check in that range")
    if a.cmd == "joins": joins(cuts, tl, a, S, fps); return
    W = 1.5; jobs = [(q[2], t - W, t + W, a.channel) for q in cuts for t in q[3:5]]
    with ThreadPoolExecutor(4) as ex: X = list(ex.map(lambda j: load(*j), jobs))
    fig, ax = plt.subplots(len(cuts), 2, figsize=(20, 2.5 * len(cuts)), squeeze=False); bad = 0; mid = int(W * 100)
    for n, (st, name, path, i, o, fd, gn) in enumerate(cuts):
        fl = []
        for k, (t, lab) in enumerate(((i, "IN"), (o, "OUT"))):
            x = X[2 * n + k]; m, floor = loud(env(x)); sound = m[mid - 2:mid + 2].all()
            if sound: fl.append(f"{lab} IN SOUND, {quiet_frames(m, W, t, fps)}"); bad += 1
            f = int(round(float(fd.get("FadeIn" if k == 0 else "FadeOut", 0)) / fps * 100)); seg = m[mid:mid + f] if k == 0 else m[mid - f:mid]
            if not sound and f and seg.sum() >= 3: fl.append(f"FADE ON SOUND at {lab}")
            if k == 0:
                g = [q for q in runs(m[mid:], 18, 4)]
                if len(g) > 1 and g[0][1] - g[0][0] < 90: fl.append(f"FALSE START? sound {i + g[0][0] / 100:.2f}-{i + g[0][1] / 100:.2f}s, pause, next {i + g[1][0] / 100:.2f}s")
            if k == 0:
                body = load(path, i, o, a.channel); q = runs(loud(env(body))[0], 3, 3)
                gaps = [f"{i + u[1] / 100:.2f}-{i + v[0] / 100:.2f}" for u, v in zip(q, q[1:]) if v[0] - u[1] >= 35]
                if gaps: fl.append("PAUSE INSIDE " + ", ".join(gaps))
            plot(ax[n, k], x[int((W - .7) * SR):int((W + (1.5 if k == 0 else .7)) * SR)], t, .7, fps, f"@{st} {name[:14]} {lab} {t:.3f}s", False); ax[n, k].set_xlim(t - .7, t + (1.5 if k == 0 else .7))
        print(f"@{st} {name[:14]} {i:.3f}-{o:.3f}s: " + ("; ".join(fl) if fl else "clean"))
    plt.tight_layout(); plt.savefig(a.out, dpi=55); print("wrote", a.out, "- look at it")
    if a.words:
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        from faster_whisper import WhisperModel
        w = WhisperModel("small.en",local_files_only=True, device="cpu", compute_type="int8", cpu_threads=4); print("openings, heard from three start points:")
        for st, name, path, i, o, fd, gn in cuts:
            y = load(path, i - 1, min(o, i + 3.5), a.channel)[::3]; y = y / (np.abs(y).max() + 1e-9) * .8; got = []
            for d in (-.8, 0, .25): got.append(" ".join(q.text.strip() for q in w.transcribe(y[int((1 + d) * 16000):], beam_size=1, temperature=0, max_new_tokens=40, condition_on_previous_text=False)[0]))
            print(f"@{st}", " | ".join(got))
        print("whole bite, plain then with stumbles kept:")
        for st, name, path, i, o, fd, gn in cuts:
            y = load(path, i, o, a.channel)[::3]; y = np.concatenate([y / (np.abs(y).max() + 1e-9) * .8, np.zeros(4800, np.float32)])
            for lab, hint in (("plain", None), ("kept ", HINT)):
                ws = [(v.word, i + v.start, i + v.end) for g in w.transcribe(y, beam_size=5, temperature=0, max_new_tokens=int(20 + 6 * (o - i)), initial_prompt=hint, word_timestamps=True, condition_on_previous_text=False)[0] for v in g.words]
                print(f"@{st} {lab}", "".join(v[0] for v in ws).strip()); q = stumbles(ws)
                if q: print(f"@{st}   STUMBLE? " + "; ".join(q))
    print(f"{bad} edges in sound, {len(cuts)} cuts checked. Not listened to."); sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
