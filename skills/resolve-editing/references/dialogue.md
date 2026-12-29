# Speech and scripted dialogue

## Required transcript preflight

### Edit Transcript panel on dialogue timelines (mandatory before handoff)

When the user works from **Workspace / Edit Transcript** on a cut that plays dialogue from a **dedicated lane** (Dialogue ISO 1/2, assembly WAV on A1, boom/lav underneath), pool metadata alone is **not** acceptance. Measured on an interview timeline: `GetTranscription()` on the camera MXF and on `dump_timeline.py --transcript` showed words for the last interview, but the panel stayed blank until the editor **soloed the dialogue lane** and **transcribed the clip** in the UI. Assistants must never leave that step to the user.

**Before** you say transcripts are ready, searchable, or fixed on such a timeline:

1. Run `resolve-core/scripts/ensure_dialogue_transcripts.py audit "<open timeline name>"` (default dialogue track **1**, video **1**). It checks every enabled dialogue-lane slice has mapped words and that each picture cut is **linked** to the matching dialogue audio at the same record in/out (within one frame slack).
2. If `audit` reports issues, run **`apply` on the open timeline** (same script; Resolve on Edit or Media). `apply` links V1 to dialogue audio per cut, temporarily disables other audio tracks while `TranscribeAudio()` runs (API equivalent of soloing the dialogue lane), polls `GetTranscribeAudioStatus`, restores track enables, saves and re-audits.
3. Put the **audit result** (issue count zero) in the report. Do **not** cite pool word counts or `dump_timeline.py` alone as proof the Transcript panel works.

**Which pool item to transcribe:** the media on the **dialogue lane** the cut actually plays (for example `FX6-clip-…-iso1.wav`), not only the camera MXF in the bin. ISO stems often use `Start TC 00:00:00:00` while the MXF uses camera timecode; transcribe and verify the stem on the timeline.

**Forbidden handoffs:** "solo Dialogue ISO and transcribe the missing clip"; linking only picture without lane audit; transcribing a random pool file while boom/lav/backup ISO stay live in the mix.

Details and API limits: `resolve-core/references/api-recipes.md` (Edit Transcript panel vs pool metadata).

### Media Pool inventory (before speech selection)

Before selecting speech, enumerate the actual candidate Media Pool items and check each item's existing Resolve transcript via `GetTranscription()`. Reuse usable native words and source timecodes first; also check preserved verified transcript sidecars. Do not assume all clips have or lack transcripts. The read-only `scripts/transcript_preflight.py` in this skill can inventory all items or explicitly selected Media Pool IDs; invoke `--help` and run with a Python environment that can import the installed Resolve scripting module. It reports per-item availability and errors without altering metadata. Review the actual text and timing, including placeholders and uncertain words, before declaring it usable. Pool inventory does **not** replace the timeline `ensure_dialogue_transcripts.py audit` above when the deliverable is the Transcript panel on a built cut.

For missing transcripts, use native `TranscribeAudio()` (and `proj.GetTranscribeAudioStatus()` when callable; poll until `JobStatus` is `Complete` on 21.2+). On long (`1h+`) multi-stream MP4s where Resolve `SpeechAnalyzer` stalls, fall back to parallel cached `faster-whisper` on the verified active audio stream (`0:a:0`). Prefer `ensure_dialogue_transcripts.py apply` on dialogue timelines so lane isolation and V1 links are handled in one pass. Native transcription mutates project metadata, so take the applicable writer claim, preserve existing transcripts, check results per clip and save. When attributing speakers in room/podium recordings, verify turn boundaries against transcript self-identifications and frame grabs rather than voice clustering alone (room reverb frequently collapses multiple speakers into 2 clusters).

Use an outside transcript for editorial work only when there is a reason to establish that it is more accurate or otherwise better than the in-app transcript; missing, unavailable or demonstrably inaccurate native text may justify a fallback. Prefer the in-app result in ordinary cases. When an outside transcript provides a verified correction, preserve the original transcript as a backup and eventually incorporate the correction into the in-app transcript, preserving or explicitly matching the actual spoken word timing. Use supported native APIs, validate timecodes, monotonic ordering and speaker associations, save and independently read back. Do not replace existing text blindly or present guessed timing as verified. Respect the user's scope and applicable permissions; do not clear transcripts to force a retry.

## Documentary chapters

### Speaker entrances

Before cutting, write the preceding idea, what the incoming speaker adds and the first point where a viewer can explain that contribution. For the opener, establish the subject, place or stakes. For later speakers, look for a concrete consequence, firsthand example, explanation or challenge. Avoid manufacturing a reply between unrelated interviews.

Start on an intelligible phrase. If using a name or role, let the person continue into their point. Hold their first visible speaking appearance until that thought lands before leaving for another speaker or B-roll. A voice starting under an establishing shot still needs a substantive first appearance. Check the first audible word, first visible frame, completion of the idea and first cutaway as separate events. A continuous interview underneath an overlay can still flash a face for half a sentence.

For example, after one person describes a problem, let another explain what was tried and what came of it. Then show the work. If the only usable on-camera moment is a fragment, choose a different entry or establish the person through sustained action and a coherent voice passage. Avoid arbitrary minimum seconds.

### Selecting and tightening

Before assigning anyone a role in the cut, review their full interview, follow-ups and alternate setups. Record timecoded answers about the problem, what people did, who helped, who benefited and what changed. Compare those answers across speakers. A person who introduces the place may also have the clearest evidence of impact. Test that fuller account in sequence before reducing them to an introduction. Log why strong unused answers were passed over.

When a partner, date, activity or outcome is garbled or missing, inspect the surrounding question and answer on the synced recorder channel. Check a second transcription against the recording, including likely acronym errors. Flag uncertain claims for verification. Never infer a missing name from a prompt or let keyword search alone exclude the passage.

- Sketch the chapter in the producer's order. For each beat identify the question it answers, the person with direct experience, an available source range and what the next speaker adds. Check field interviews and later summaries alongside the existing selects. A summary may work better as a bridge or ending. A location or action can introduce a person before their name.
- Count distinct speakers by face and voice. Several clip IDs, interview setups or microphones can belong to one person. Check whose experience is missing, especially when the lead describes work another participant demonstrates. Use a second voice when it contributes knowledge, contrast or consequence. Avoid a speaker quota.
- Inspect the waveform visually on both sides of every dialogue join using the routed channel and actual source offsets. Mark the edit line, inspect consonant attacks, sustained vowels, breath and room tone, then inspect the revised join again. For a continuous word or phrase, preserve its waveform across the seam. For separate thoughts, let the first one settle and leave the next attack intact. Check linked picture, subframe audio and read back the actual change after trimming. A quiet frame or waveform picture alone cannot certify the spoken result.
- Audition the actual routed recording around both sides of each proposed cut. Automatic transcripts can merge repeated words, hide a restart or miss an off-camera prompt. When the editor hears a repetition, compare the attempts on the recording even if two transcripts agree. Try the clean complete delivery first.
- Play each dialogue splice without music or coverage, then with its preceding question or setup and the next bite. Preserve attribution, negation, qualifications, cause and natural cadence. Reject edits that turn uncertainty into certainty or imply a different answer. If the splice sounds broken, change the phrase or take before covering it.
- For timecoded notes, retain the reviewed timeline name, frame rate, chapter or master origin, original source and range. After the recut, find each revised beat by source and meaning and record its new position. This also catches a note applied to the wrong chapter after an earlier trim.

## Select and assemble

For interviews and speeches, review the complete relevant source and its surrounding context. Establish the subject, the meaning and speaker's perspective and the relationship to the preceding and following material before shortening. The section is the unit that has to make sense. Record that relationship in one sentence, then the exact assembled words in that order, the source pieces and joins, which earlier bite holds the noun for a later pronoun, what kind of claim each clause remains, the omissions and any uncertain speakers. A clause may move earlier or later inside the section. The first words the audience hears name the subject, unless the previous section already did. A later bite may use a pronoun, or a short trailing fragment, only after that name has been heard. Moving a clause does not change its certainty: an observation stays an observation and an expectation stays an expectation. A trailing fragment is a button after the section has already said the thing and it cannot open the section. When the brief, the script, or a producer note already names the order, keep that order. Duration follows meaning. A soft duration is a ceiling: once the relationship survives, stop. Each word stays whole. A cut lands in the breath or the pause, not inside the word. Search hits and attractive fragments are not editorial acceptance.

- **One idea per bite:** Read the trimmed transcript in order before calling a section finished. A bite can contain several sentences developing one idea. A speaker can carry multiple connected bites. Check caption phrasing separately from the point at which the audience has understood the contribution. End on the noun or the button. Cut a tail that is only and, we, so, or where (`"the station. We"`, `"on Tuesday. So"`, `"the building where"`). Drop a scrap shorter than a phrase (`"this is actually"`). When the next bite starts with so that, where, or and, either hand the previous bite straight into it or skip the throat-clearing and keep the button (`"the last bus leaves at six"` into `"so we run our own"`). Do not repeat a fact the previous speaker already landed: once a role has been given, the next bite does not give it again. For each place, keep this order: what the place is, who holds it, the work that is happening, who came in and why, what they hope, then a resident who has already done the thing. The same order is the build for the next place. Not listened to is still not listened to: the transcript test does not replace hearing the join.

- **Group speech selects per speaker (verify across clips visually):** For a speaker selects reel only, never scatter one speaker's bites across unrelated speakers or pull orphan setup lines out of a story. Inspect a contact sheet of source frames to catch clips of the same speaker captured at different times or camera angles and lay all coherent selects for one person contiguously in a dedicated Speaker Block separated by 2s black gaps. Name the block with subtitle cues or a text card the editor can read. Do not use markers as that label.
- **Selects and speech examples below.** The grouping, black gaps and opening formulas are for the specified formats. In a finished documentary, order voices by the developing story and apply the first appearance rule before compressing speech.

- **"Name-Then-Rephrase" lead-in pattern (measured):** When a strong descriptive bite opens on an unanchored pronoun (`"She answers every letter herself"`), lead immediately with a crisp thesis/name bite from the same speaker (`"Sam runs the library"`, `1.5s`, even from another camera angle of the same speech) right before it. That anchors the subject name first, lets the second line unpack/rephrase what thesis means and provides a natural angle change across the edit.
- **Clause-level distillation & silence-bridge stitching (measured):** When building tight speaker selects (not full raw verbatim string-outs), distill at the clause level instead of leaving multi-sentence tangents, verbal preambles (`"So I want to say"`, `"But..."`), trailing echoes, or multi-second breath pauses (`(...)`) inside sentences. Stitch subject-to-predicate phrases directly across hesitation gaps (`"the library is"` directly into `"open every day..."`) and jump directly to the emotional button (`83.4s -> 24.2s`, `3.4x` tighter with clean 2f/3f anti-click fades where needed).
- **Greeting + distant-thesis cold-open spine & repeated-pronoun elision (measured):** On long multi-topic speeches, discard setup and logistics when building an opening and pull together `Place Greeting` (`"Welcome to the library"`) + `Named Event Reason` from anywhere in the speech (`"Today we open the new reading room"`, minutes later in the same clip) -> one short line about the subject (`"Sam planned it, Sam built it"`). When stitching consecutive lines about the same subject, trim off redundant repeated subject pronouns at the second clip head (`"(Sam) built it"`) so both bites fuse into one compound sentence.

For scripted scenes, map story beats and lines to takes. Frames reveal angle and action but cannot establish sound or lip sync; different takes are not synchronized merely because their text is similar. Use the same performance for visible speaking and its audio, or explicitly verify a valid sync/ADR approach. Preserve needed pauses, reactions, breaths, complete words and natural handoffs. Watch for directions, repeated prompts and unintended double dialogue. Treat ASR as fallible, especially dialect, child speech and speaker labels; impossible timing is not an edit bound.

Translate native source timecode to source frames with the actual source start, rational rate and drop-frame convention; don't confuse source and record time or infer rates from a label. Check word onsets and ends, handles, channel, sync and selected source ranges. For linked external audio, verify offset and actual full coverage, including gaps. Independently read back the placed in/out points and reconstruct the words that are actually present. Small SDK rounding can be acceptable if actual words and handles remain intact; complete the same appended items rather than duplicating them. Technical correctness, intelligibility and the user's editorial acceptance are separate.

Treat producer paraphrases as intended meaning, not exact search strings. When that note names an order, assemble the beats in that order and preserve complete thoughts; distinguish a close match from an unverified detail instead of inventing words. Check surrounding speech for prompts, speaker changes, fragments and the beginning of the next sentence. A word-timing list limited to the selected range can hide a clipped opening or trailing word: inspect the full native context and source handles on both sides. When native words are missing or demonstrably inaccurate, use a better justified source-audio check with enough context, not a tiny window whose first or last word timing may be forced to the window boundary. Model timestamps, language identification and diarization are provisional; related models do not constitute independent human confirmation and waveform energy cannot identify a phoneme or prove intelligibility. Compare actual source samples and timing, allow uncertainty and listen before making a speculative cut when evidence conflicts. Match any verified corrections back to in-app timing as described above.

If recovering a necessary onset or tail needs more room, consider a linked picture/audio trim or a controlled multi-track ripple that preserves preceding words, subsequent story, score, overlays and sync; check handles and actual quantized offsets first. See [timeline assembly](timeline-assembly.md). Independently recheck source ranges and joins after edits. Machine transcription, nonzero signal and matching metadata can support a check but cannot establish audible Resolve output, translation accuracy or natural pacing; identify the precise points requiring listening when it is unavailable.

## Time bases and cut points

A native transcript uses the time base of the item it was generated on: a transcript on a recorder file runs in recorder time (usually from zero) and a transcript on the camera clip uses camera timecode and may cover only part of the clip. Never use a time from one as if it belonged to the other; map through the linked audio offset and prove the map with a picture frame whose timecode burn-in matches. Word times can lead or lag the audible word by a few frames, differently per file, so set cuts on levels measured around the first and last word, not on the transcript boundary. A piece planned to stand alone or open a section must name its subject; list in the plan which pieces depend on an earlier bite for a pronoun. Mark words the transcript renders doubtfully and never place a cut inside one. See [source sync and cuts](source-sync-and-cuts.md) for the formula, the helper scripts and the plan-file contents.

## Finding takes is not choosing the take [CRED-4, davinci-resolve-mcp, MIT: idea only]
A transcript or `resolve-tool search` finds every take of a line; it cannot tell which one is right. Performance is most of what makes a take work and none of it shows in a waveform or a transcript: the take that plays is often the least fluent one, because the hesitation is the acting. Use the tools to gather the candidates and the clean safety take, then choose by looking and listening (or leave the choice to the editor). A first string-out should run generous (handles, every candidate): trimming is fast and visible, recovering discarded material is slow and invisible. Native transcripts can also collapse a restart ("I want to, I want to play") into one clean sentence, so confirm the boundaries of a hit against the picture and sound before cutting on it.

## Searching native transcripts for a producer beat

The preflight inventories availability only (per item: status present, empty or missing, segment and word counts); it ran over a Media Pool of about 1,100 items in about a second and reads nothing it does not report. To search wording, read `GetTranscription()` for the items that have words (it returns a dictionary with `language` and `segments`, each segment carrying timed words) and search all of them, not only the clips already on the timeline. Look for the topic and its likely paraphrases together, for example the subject plus an objection or contrast term and report the closest real passages with clip and time. When no passage matches the requested detail, say it was not found in the available transcripts rather than loosening it into a different claim. A large count of missing transcripts is usually mostly non-dialogue assets: count the missing ones within the interview and speech bins before deciding more transcription is worthwhile.

## Cut edges: words and phrases must not start or stop harshly [measured]
Of 16 interview cuts, 12 opened or closed inside speech: speech at the very first frame (no breath before it), or still running at the last frame (two cuts had no pause within 1.5 s). Check this on every interview cut before calling it finished.
- **Measure, do not read word times.** `resolve-fairlight/scripts/audio_edge_lint.py "<open timeline>" --tracks 1 2` uses the camera mic (always in sync with the picture) as the speech reference, compares the first and last 120 ms with the cut's speech level and noise floor and prints the pause (in frames) the edit would need to land in. A cut lands in the breath or the pause. Handles: 6 to 8 frames of breath before the first word, 8 to 10 frames of tail after the last.
- **The real fix is moving the edit point into the pause.** On Resolve 21.2.2 trim in place with `SetLeftOffset`, `SetRightOffset` and `MoveItems` (steps below). On 21.1.0.14 those calls do not exist: rebuild the cut on a NEW timeline with wider or tighter ranges and keep the old one. Say which was done.
- **Fades do not rescue a clipped word** and a fade out plus fade in at a join leaves a hole in the room tone. Do not use `audio_edge_lint.py --apply-fades` as a routine step. Follow the join rule below. Report which cuts still need the edit moved.
- Never fade abutting items to change level (the V-dip) and never pad a handle with another word.

## Work in two passes, with story approval between them
1. **Assembly, from the transcript.** Choose lines and order. Leave loose handles. Check each chosen line for restarts and fillers now, because they can change which take is used.
2. **Story approval.** The editor approves order, speakers and what goes. Do not refine lines that may still be cut or moved.
3. **Refinement, from the waveform.** Frame-exact edges, stumbles out, a join chosen for each cut, then cutaways over the picture jumps.
4. **Cutaway rhythm.** Look again at every cover that hides a jump: is one shot enough, or does the line want two? Method: [picture](picture.md#cover-a-jump-cut-like-an-editor).
5. **One listen.** Hand over a short list of the riskiest joins first.

Say which pass a timeline is at when handing it over. An assembly is not finished dialogue.

## Word-accurate trims: transcript finds the line, waveform makes the cut
Use this on every spoken cut before showing it. The case behind it: a speaker starts a phrase, stops and says it again. The cut was placed from the transcript and kept the false start. Transcript start times for the word ranged over more than a second and all of them were early; the waveform showed the real start. Most transcript passes dropped the false start without a sign.

1. **Find** the line in the transcript. Treat its times as a rough area only, never as the cut.
2. **Check for a restart.** Transcribe the opening from several start points and compare. A short burst, then a pause, then the sentence is the usual shape of a false start. Start on the clean, complete delivery, including past any small sound between the two attempts.
3. **Pick the frame** on the waveform: `word_edges.py zoom <file> <seconds> --out <png>`. Cut in the quiet dip just before the first sound of the word. End after the last sound, including a trailing "s", "t" or "f": these are quiet, look like noise and are easy to slice.
4. **Trim** picture and sound by the same amount, then close the gap and move the cutaways and titles with it.
   - Snapshot first. Move the clips far down the timeline, trim, then place them back in order, so a longer clip never overwrites its neighbour.
   - 23.976 picture in a 24 fps timeline can trim one frame differently from the sound. Read both durations back and correct before placing.
5. **Choose each join** (straight cut, crossfade or fade): see the join rule below. Never put the same fade on every cut.
6. **Check every cut:** `word_edges.py check "<timeline>" --out <png>`, then look at the sheet. Fix every IN SOUND or FADE ON SOUND flag, or say why it stays. FALSE START? is a prompt to read the words: short natural phrases trigger it too. `--words` takes about 15 to 20 s per cut, so use `--from` and `--to` for 2 to 4 cuts at a time, one run at a time.
7. **Report** the cuts with no clean gap (two words run together) so the editor can listen to those first. An assistant sees the waveform; it does not hear the cut.

Run it with the bundle interpreter (numpy, matplotlib and optional faster-whisper). Tested on the old cut, where it found the restart and a sliced trailing "s" and on the fixed cut, where no edge landed in sound. It reads the source file mix; pass `--channel` when the speaker is on one channel.

### Do not hand over tight trims
The editor had to extend several trims. The approved cut was compared with the cut list first built from. Some differences came from later assistant passes, so read this as the pattern, not a count of the editor's fixes.
- **Endings were cut too close.** Six lines ended 4 to 10 frames later in the approved cut. Leave the 8 to 10 frame tail and let the last word finish and the room settle. Shorten it only when another word starts there.
- **Openings carried stray words.** Three lines started 14 to 23 frames later in the approved cut. Start on the first word that matters, not on a lead-in, a filler or half a restart.
- **Fewer pieces beat more pieces.** Do not chop a line into fragments to remove small hesitations. If a line needs three or more splices, use another take, or cut the thought.
- **Once the editor has adjusted a voice cut, it is locked.** Later passes work around it. Report a doubt about it; do not re-trim it.

### Join rule: not every cut gets a fade
Fading every join makes the sound drop out for a moment each time. Decide join by join. `word_edges.py joins "<timeline>"` measures the room tone and quiet handles on both sides, suggests one and flags DIP where fades leave a hole.

| Join | Use |
|---|---|
| Same clip or same room, tone matches (within about 3 dB) | **Straight cut**, no fades |
| New speaker, mic or place, or the room tone steps | **Crossfade**, 4 to 6 frames, so one room blends into the next |
| Tone steps but a word sits right against the cut | **2 frame crossfade** or a straight cut, then listen |
| Jarring or abrupt cut that neither fixes, or a deliberate pause | **Fade or dip**, on purpose |
| First and last clip of a section | Short fade in or out if nothing plays under it |

- Clear both fades to 0 before adding a crossfade.
- `item.AddTransition({'type': 'Cross Fade +3 dB', 'category': 'audio', 'position': 'start', 'alignment': 'center', 'duration': 6})` on the incoming audio clip. Equal power (+3 dB) suits two different room tones; a 0 dB crossfade dips a little between them.
- A crossfade plays sound from beyond both cuts. Keep half its length inside the quiet handle on each side, or it brings in part of another word.
- Read the clip positions back afterwards. Used on Resolve 21.2.2: 7 crossfades placed, no clip moved. Not yet judged by ear.

### When a clean-looking join still jumps
Matching loudness does not make a join safe. Two causes to look for, both flagged by `word_edges.py joins`:

- **The voice stops dead (TIGHT).** The words run together, so the cut lands in a tiny dip and the first word loses its tail. If the speaker repeats a word ("the, the door"), join INSIDE it: go out partway through the first one and in at the same point of the second, with a 2 frame crossfade. Try a few frame pairs offline and keep the pair whose sound matches best, then roll the edit so nothing else moves. If it still sounds edited, put the repeat back: a natural stumble beats an audible cut.
- **The background changes (BACKGROUND CHANGES).** A hum, engine or insects behind one side only. Lay a short piece of that speaker's own background from the same clip on a second track, with a long fade in before the join and a short fade out after it. Check that the piece has no speech in it.
- Removing a pause also removes the time the background took to build. Check the tone again after every pause you take out.

Verified by waveform, tone levels, re-transcription and listening to both joins.

`joins` still flags a join after these fixes: it reads one track, so it cannot see room tone laid on another and it cannot tell that a join inside a word is deliberate. Note those as handled in the report. Do not keep re-cutting them.

### Stumbles inside the bite, not only at its edges
Clean edges do not make a clean line. One interview cut passed the edge check and still opened with a lead-in, a broken word and an "um", like "Well, so the lib- the library is, um, open late". The plain transcript printed it as a clean sentence.

- **Find them:** `word_edges.py check ... --words` transcribes each whole bite twice, plain and with a hint that keeps stumbles in and prints STUMBLE? and PAUSE INSIDE. Compare the two readings.
- **Confirm each one:** the hint can invent an "um". Look at it with `zoom` before cutting. A real filler is its own sound, usually after a pause.
- **Remove** conversational lead-ins ("alright, so", "yeah", "well"), broken starts and fillers. Start on the complete attempt. If its small first word ("the") runs into the broken one, start on the next word with a clean gap in front ("library is open...").
- **Keep** pauses that give the line its rhythm and any word that carries meaning or doubt ("I think", "maybe"). Do not scrub a person until they stop sounding like themselves.
- **Splice:** end piece one in the quiet after its last word, leave 2 to 4 frames of that quiet as a breath, start piece two in the dip before the next word. Check the last frames for the first sliver of the next word.
- **Hide the picture jump:** a cutaway first. If the speaker must stay on screen (a new face, a title running), punch in about 12% on the second piece when the source is larger than the timeline. Hold the title across the join.
- Afterwards run the check again on the result and read the words back.

### When no clean cut exists: voice patch
**Look for the real words first.** Before any generated voice, transcribe the speaker's whole interview and list every phrase end with the pause after it and the pitch across the last word. On one job the garbled phrase existed as a clean full stop elsewhere in the same clip. Two rounds of voice work were wasted because this was not checked.
- Join inside the tiny silence before a hard consonant ("ch", "t", "k"), not between words that run together. Starting at a word that runs on from the one before dragged in its last sound; starting at "ch" was clean.
- Test a few frame pairs by transcribing each join, keep the best, use a 2 frame crossfade. If the length matches within a frame or two, the original picture can stay.

**If the words do not exist, first try a different edit.** Only with explicit approval from the speaker and producer for the exact wording and synthetic voice use, a local F5 patch is an option. Do not bend the pitch of the real recording to fake a full stop: the editor heard a garbled result.
1. Check the real words first. If a transcriber mishears the original, the recording is unclear and no trim or pitch change will fix it.
2. Reference: the speaker's own sentence, 5 to 8 s, cut right before the words to replace, so the new words continue the same breath and pitch. A reference from another moment came out far too high.
3. Text: end on a plain full stop, with nothing after it. Dots plus a second sentence made the speaker sound as if there was more to come and the editor rejected it. Use a reference in which the speaker really finishes a sentence and generate the whole phrase from the last natural pause, not only the final words. Follow the speech with several seconds of room tone, so stretching the clip never uncovers more talking.
   - **Judge the takes yourself, do not hand them over.** Plot waveform and pitch beside the speaker's own real full stop. Look for pitch stepping down through the whole phrase, a drop of about 5 semitones below the line's middle on the last syllable, each syllable of the last word quieter than the one before and a similar last word length. The rejected take sat flat at about 80 Hz: low, but no fall. Look at the plot as well as the numbers, because wind rumble fools the end detection. Keep the pitch plot and ask the editor to confirm the final take.
4. Run `resolve-fairlight/scripts/f5_line.py` with several seeds and `--approved-voice` only after approval. Keep takes that transcribe word for word, fall in pitch at the end and match the real timing (within about 0.1 s if the face is on screen).
5. Replace the fewest words possible. Splice at the quietest instant before them, match tone and level to the real words and finish on room tone from the same recording. Start the file 1 s early with the real voice, so the timeline cut falls inside identical audio.
6. Name it as a synthetic line in the report and make sure the speaker agrees. Transcript, pitch and spectrogram all passed on a take the editor rejected, so they cannot prove finality. The speaker and editor must approve the result by ear.

Fallback: Resolve's own voice tools.
- Custom Voice through the API returns None on 21.2.2 too (four WAV formats tried). Use the dialog route in resolve-fairlight `references/audio.md`, with GUI permission.
- Room tone for a bed must be checked for word tails: a bed cut from a pause carried the end of a word and the editor heard it. Scan the whole file for the quietest 0.7 s window and use that.
Order: another take of the same word from the same speaker, then hiding the join under a cutaway with room tone, then a generated patch.
- `Project.GenerateSpeech({...})` makes speech from text (350 characters at most) with `VoiceModel: 'Custom Voice'` and `CustomVoiceFile`. It needs the AI Speech Generator extra. Set `AddToTimeline` to False and place the result on its own track, with the original kept disabled.
- The AI Voice Training extra is for Voice Conversion. The scripting API lists no call for training or converting, so plan on the Resolve screen for those, with GUI permission.
- Real people: patch only a word the speaker actually said, to repair it. Never create a new statement or change the meaning. Get the editor's yes for each patch, confirm the speaker has agreed to their voice being copied, name the clip `AI-PATCH <speaker> <word>` and list it in the report.

## Words must fit the place the speaker is cut into
- Before placing a bite, compare where the interview was filmed with the scene around it. A line such as "I work in the shop down there" tells the viewer the speaker is somewhere else. If the scene is already in the shop, choose a line that does not point away from it, or run the voice over pictures of the shop.
- Introduce a new speaker with a complete thought that continues the previous beat, with the name caption on that shot.
- Order for a section about a group: place and history, what the group is for, the work each person does, who benefits, setbacks and support, then the closing idea.
- **Clipped last words:** transcript word times can sit up to a word early or late around pauses. For every bite, print the level for about 14 frames past the out point and transcribe the bite again with 60 extra frames. That check finds lost endings that look right in the first timings.
- Location ambience: check the camera channel for dead audio, wind and faint voices before using it. If none is clean, a quiet library bed that suits the place is acceptable; say that it is library sound.
