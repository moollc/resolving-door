# Words against picture

Use this offline check to spot a mismatch between a spoken claim and the picture. First verify the source map against the current cut and its actual audio routing. Include only enabled items. Use a single dialogue lane, with any overlaps resolved to one speaker at a time. Record offsets are relative to timeline start. Ends are exclusive. Source offsets are frames into the file, with the source rate expressed as a number. Select the recorder file and channel that plays. The audio stream is zero-based, the channel is one-based within that stream.

    {
      "fps": 24, "frames": 96,
      "audio": [{"start": 0, "end": 96, "source": 240, "source_fps": 24, "path": "/abs/interview.wav", "stream": 0, "channel": 2}],
      "video": [{"start": 0, "end": 96, "source": 120, "source_fps": 25, "path": "/abs/scene.mov", "track": 1}]
    }

Use the bundle Python. Prefer existing checked words in the form [["first", 12], ["word", 18]]. Otherwise use a cached faster-whisper model for an offline draft. Supply fresh output paths.

    python3 scripts/words_vs_picture_transcribe.py map.json words.json --model /abs/local-model
    python3 scripts/words_vs_picture_sheet.py map.json words.json pages

Each tile shows the highest visible track at the midpoint of a span. Check the actual composite for titles, effects and transitions. Review the sound against the picture in motion, then use the source waveform for trim decisions.
