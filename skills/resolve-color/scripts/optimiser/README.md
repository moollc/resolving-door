# Grade optimiser

Use a fresh work directory and a duplicate timeline. Inspect the actual node chain before using this RED-specific CDL template. The first node receives contrast and temperature, the trim node defaults to 4. Use clean nodes on a dedicated grade version. The editor must approve the clips, grade version and viewer access first.

Supply a JSON job. All frames are offsets from timeline start. Each item is [clip name, video track, item start]. Patches are [left, top, right, bottom] in full-resolution pixels. Prefix neutral areas with n_. Put matching approved PNGs under work_dir/pass1/ as pass1_00024.png etc. Include each patch and cut frame. This is an example, not a preset.

    {
      "timeline": "Grade pilot",
      "version": "Pilot",
      "work_dir": "/abs/grade",
      "pilots": [["Wide.R3D", 1, 0]],
      "items": [["Close.R3D", 1, 48]],
      "patches": {"24": {"skin": [160, 150, 250, 220], "n_wall": [90, 120, 140, 170]}},
      "cuts": [24, 60]
    }

Run the following with the bundle Python on the open Color page. Start with one pilot. Check the clip, version, camera transform and fresh exports before continuing.

    python3 drive.py /abs/job.json eval 1,1,1,1,0,1,1
    python3 drive.py /abs/job.json opt 1,1,1,1,0,1,1 12
    python3 clipopt.py /abs/job.json 12

The global pass writes opt/best.json. The second pass tunes approved non-pilot clips. CLIP narrows the selection by filename. Check the final stills against the approved reference before saving. These tools change live grades and require a snapshot, a rollback version and a diff.

Hard-won rules (also in SKILL.md): wait 0.5 s after every SetCDL before exporting a still; re-evaluate the final
state fresh; a repeated identical result on two different frames means a stale export; the cost must include
chroma and skin hue terms or the optimiser trades colour for luma; judge the worst frames by eye, not by the score.
Run with `SPEAK=0` when silent. Needs the bundle Python (numpy, PIL).
