# Campus Chalo demo

[Timed English captions](Campus-Chalo.srt) · The generated MP4 is kept outside source control.

The AWS edit runs 2 minutes 58 seconds at 1080p30. The animated scenes use procedural Canvas 2D, layered backgrounds, articulated characters and a synthesized score. App shots are stills captured in Chrome with camera motion, tap indicators and radar rings added during editing. The signup example uses a disposable replay account. The subsequent matching story uses the seeded fictional accounts. The map positions are simulated. No live model inference, automatic cab booking or production AWS access is implied.

## Rebuild on Windows

Fog changes an 08:10 arrival to 09:20. After the walk to the gate, the noon departure means a 145-minute wait. At 01:41 the film shows the proposed [AWS infrastructure](../backend/template.yaml). At 01:54 the animation explains the optional Amazon Bedrock ranking step in [ranker.py](../backend/ranker.py). Bus feasibility and group eligibility come from [planner.py](../backend/planner.py). In replay, the model is bypassed. The 13-second architecture insert uses aws-lines.json and source frames from seconds 165 through 178.

Use a machine with Chrome, Node.js 23, npm, Python 3.13, NumPy, SciPy, FFmpeg and FFprobe. The composition uses the Windows Segoe UI and Georgia fonts. Run these from the project root.

```powershell
npm.cmd ci --prefix film
New-Item -ItemType Directory -Force film/build,film/assets
node film/capture.cjs
node film/voice.mjs
python film/score.py
node film/render.cjs
node film/render.cjs 0 15
node film/render.cjs 15 66
node film/render.cjs 66 101
node film/render.cjs 165 178
node film/render.cjs 101 114
node film/render.cjs 114 141
Copy-Item film/build/114.mp4 film/build/votes.mp4 -Force
node film/render.cjs 141 165
python film/assemble.py
ffmpeg -xerror -v error -i film/Campus-Chalo.mp4 -f null -
```

Capture starts its own replay server on port 8143 with a new SQLite database. The supplied assets let you skip capture for the same edit. The first voice run fetches [Kokoro](https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX) and synthesizes the narration locally with the af_heart voice. For a script change, move the corresponding cached numbered WAV out of build before regenerating it. Edit lines.json for timings, render.cjs for the camera and scene sequence, world.cjs and people.cjs for the animation and score.py for music and sound effects. Running render.cjs without times writes a contact sheet to build/story.jpg.

The filmed application includes [Storyset illustrations](../web/art/CREDITS.md) and [OpenStreetMap data](../web/vendor/patna-map-LICENSE.md). Retain credit in the film and include links to https://storyset.com and https://www.openstreetmap.org/copyright in the description if publishing.
