# Lift quiet or whispered dialogue without touching the rest of the mix

For a mix that is approved except for one or two soft voices that are hard to hear. Status: method researched and measured, **not yet confirmed by ear**. Until the user has picked a variant by listening, say "not listened".

## Rule of scope
Only the clips the user named change. Every other sample of the mix must stay identical to the approved render and the script proves it (`outside_windows_max_diff`). A louder fader on the clip alone is not the answer when the clip is already near full scale (measured: a line at -0.4 dBTP went over 0 dBTP with +2 dB).

## Method (what the sources support)
1. **Clean and shape the voice first.** High-pass about 80 Hz. A presence boost of 2 to 3 dB around 2 to 5 kHz (S1, S2). Keep boosts modest: cutting the competing sound often reads more natural than boosting the voice (S1).
2. **Whispers need a de-esser and gentle compression.** A presence boost raises breath and "s" sounds and compression evens the soft, uneven phrases without lifting noise (S1). *Whisper-specific advice is an inference; none of the sources tested whispers.*
3. **Carve the music, do not only duck it.** Static EQ cut on the music in the speech band, 2 to 4 dB at 2.5 to 5 kHz (S2), or 1 to 3 kHz (S3), plus 200 to 400 Hz to clear the voice body (S3). A broadband sidechain duck lowers all the music and does not target the voice band; keep it shallow, about 1 to 2 dB, ratio 2:1 or less (S4). The two do different jobs: carve for constant masking, duck for level while the voice speaks (inference from S2, S3, S4).
4. **Judge the gap in loudness units, but listen.** AES work on TV ducking reports about 10 LU between commentary and music and non-experts preferred a gap about 4 LU wider than experts did (S5). Measured gaps do not prove intelligibility: a voice can sit 17 LU above the music and still be hard to follow if it is a whisper (measured).
5. **Fairlight's own tools (Studio and free differ, check the installed build):** Dialogue Leveler lifts soft dialogue and rides loud dialogue down ("More lift for low levels" preset, Lift Soft Dialogue, Reduce Loud Dialogue, Output Gain); Voice Isolation mainly removes noise and music from a recording (Studio only per most sources); Dialogue Separator is aimed at room echo (S6, S7, S8). One source: if only two words are wrong, manual gain is cleaner than either. The scripting API cannot set any of these.

## What the API can and cannot do (Resolve 21.1.0.14, checked)
- No EQ, compressor, Dialogue Leveler or Fairlight automation through scripting; clip gain is flat per clip. So the audition and the final fix are built offline, then placed as new clips (`append_audio.py`) with the originals disabled (`disable_item.py`), never deleted.
- **Bounce the stems from Resolve** (exact levels, fades and crossfades), voice = the dialogue track alone, music = every other track:
  - Do track toggles on the **Color or Edit page**, read `GetIsTrackEnabled` back and restore afterwards **after** `OpenPage('color')`. The render switches Resolve to Deliver and toggles set there do not stick: one run left tracks 2 to 10 disabled until they were re-enabled on Color.
  - Wave has no codec in `GetRenderCodecs('wav')`. Render QuickTime with `ExportVideo: False`, `ExportAudio: True`, `AudioCodec: 'lpcm'`, `AudioBitDepth: 24`, render mode 1 (Single clip), whole timeline; then `ffmpeg -vn -c:a pcm_f32le` to WAV. Reset render mode to 0 and reopen Color.
  - Prove the stems with a null test: voice + music against the approved render must leave a residual below -70 dB (measured: -82 dB overall).
- Then `python3 scripts/quiet_dialogue_ab.py --voice v.wav --music m.wav --out /abs/dir --window name:startFrame:endFrame ... --reference approved_mix.wav`. It writes original and soft, medium, strong versions, prints the voice-minus-music gap, mix LUFS and true peak per window and the outside-the-windows identity check. It levels the processed voice back to the clip's own loudness before adding the variant's net gain, because the compressor otherwise lowers the voice (the first run dropped it by 8 LUFS).
- Send the full-length audition files to the user and wait for the ear pick. Apply only the picked variant. Report: measured, not listened until they pick.

## What to expect from the variants (measured on two soft lines, not listened)
The voice sat 13 to 18 LU above the music in the original and was still hard to follow. Soft: same loudness, about 2 dB lower peak. Medium: about +0.9 LU. Strong: about +1.9 LU, with the peak still under -1 dBTP. Outside the windows every sample was identical.

## Citations
Source quality: S5 is a peer-reviewed conference paper; the rest are trade articles, study guides and tutorials. Pages were found by web search and the summaries were not checked against the full pages. Check the Resolve edition claims in the installed build.
- S1 Fiveable, dialogue mixing and processing for clarity. The page is no longer online.
- S2 ProSoundWeb, balancing dialog in post production (2.5 to 5 kHz, 2 to 4 dB mirror cut and boost): https://www.prosoundweb.com/in-the-studio-balancing-dialog-in-post-production/
- S3 Fiveable, sound mixing basics (low-mid cut on music, 1 to 3 kHz space). The page is no longer online.
- S4 Sound on Sound, Duck Tales (sidechain ducking, low ratio, frequency-specific ducking is hard): https://www.soundonsound.com/techniques/duck-tales
- S5 Torcoli et al., background ducking for TV, Salford repository (10 LU, non-experts +4 LU): https://salford-repository.worktribe.com/OutputFile/1489990
- S6 DaVinci Resolve Club, Voice Isolation vs Dialogue Leveler: https://davinciresolveclub.com/voice-isolation-vs-dialogue-leveler/
- S7 Larry Jordan, comparing Resolve 20 AI Voice Isolation, Dialogue Leveler and Dialogue Separator: https://larryjordan.com/articles/compare-ai-voice-isolation-ai-dialogue-leveler-ai-dialogue-separator-in-davinci-resolve-20/
- S8 DaVinci Resolve Club, the 33 Fairlight effects: https://davinciresolveclub.com/davinci-resolve-audio-effects/
