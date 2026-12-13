# Demo video

`out/librarian_demo.mp4` (about 100 s, 1280×800, H.264) and `out/librarian_demo.gif` (a 960 px preview).

Everything shown is from SimEMR: generated, fictional patients. The video is not real patient data and not a medical device.

## What it shows

1. A cluttered EMR chart.
2. One toolbar click: the panel fills in while the chart is read.
3. Summary, labs with trends, and a source viewer for every value.
4. Medications, the timeline and the checklist.
5. Teaching the path once; the next patient is read with no click.
6. Naming an unknown local lab name ("Kalium" → potassium). The values show up marked "your term".
7. The rules screen.

## Re-record

```
cd extension && node build.mjs --test && cd ..
.venv/bin/python demo/record_demo.py
```

Needs ffmpeg (`brew install ffmpeg`) and Playwright's Chromium and ffmpeg (`.venv/bin/python -m playwright install chromium ffmpeg`).

## On GitHub

GitHub plays an mp4 in a README when you drag it into the web editor; it uploads the file and inserts a link. A GIF committed to the repo also shows inline:

```
![Librarian demo](demo/out/librarian_demo.gif)
```
