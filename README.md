# motion-lab

Code-driven 2D motion graphics: describe a film as JSON, get an mp4. Pillow
draws every frame, ffmpeg encodes it. No GPU, no browser, no After Effects, no
AI model — so the same film renders identically on a weak laptop and in Google
Colab.

Made for data explainers: titles, bullet panels, bar / line / race charts,
counters and quotes, with a B1 minimal line-art presenter and optional
voiceover.

The presenter replaces the old cartoon figure. It is drawn with fine pen
strokes on near-white paper, using the bundled Caveat hand font; see
`assets/CREDITS.md` for the font and SFX licences.

## Quickstart

```bash
pip install -r requirements.txt          # pillow, edge-tts
python render.py films/b1-demo.json --quality draft   # fast preview
python render.py films/b1-demo.json                  # 1080p30
```

Output lands in `out/`. Add `--sheet preview.png` for a contact sheet of every
scene, which is the fastest way to check layout before a long render.

## Colab (one cell)

```python
# motion-lab in Colab. Paste, run, watch the video at the bottom.
import os, shutil, subprocess, sys
from pathlib import Path

REPO, FILM = "https://github.com/DrNitz/motion-lab.git", "films/b1-demo.json"
VOICE, QUALITY, SAVE_TO_DRIVE = "en-US-AvaNeural", "final", False
WORK = Path("/content/motion-lab")

def run(cmd):
    print("$", cmd if isinstance(cmd, str) else " ".join(cmd))
    subprocess.run(cmd, shell=isinstance(cmd, str), check=True)

run(f"{sys.executable} -m pip install -q --upgrade pillow edge-tts")
if shutil.which("ffmpeg") is None:
    run("apt-get -qq update && apt-get -qq install -y ffmpeg")
if WORK.exists():
    run(f"git -C {WORK} pull -q --ff-only")
else:
    run(f"git clone -q {REPO} {WORK}")
os.chdir(WORK)

out = Path("out") / f"{Path(FILM).stem}.mp4"
run([sys.executable, "render.py", FILM, "--quality", QUALITY, "--voice", VOICE,
     "--out", str(out), "--sheet", "preview.png"])

if SAVE_TO_DRIVE:
    from google.colab import drive
    drive.mount("/content/drive")
    dest = Path("/content/drive/MyDrive/motion-lab"); dest.mkdir(parents=True, exist_ok=True)
    shutil.copy(out, dest / out.name); print("saved:", dest / out.name)

from IPython.display import Image, Video, display
display(Image("preview.png"))
display(Video(str(out), embed=True, width=960))
print("file:", out.resolve())
```

Renders are cached per scene, so re-running after an edit only redraws what
changed. A disconnected Colab session therefore costs you one scene, not the
film.

## Automatic rendering (GitHub Actions)

Push a change to `films/`, `data/`, `motionlab/` or `render.py` on `main` and
the **Render films** action renders the film at 1080p30, then attaches the
mp4, `.srt` file and contact sheet to that run. Download them from
**Actions → latest run → Artifacts**.

For a one-off render, use **Actions → Render films → Run workflow** and pick
the film, quality and voice from the dropdowns.

No Colab and no local machine needed — the runner uses the same `render.py`.
Runs start from scratch, so a full set of films takes a few minutes.

## A film is just JSON

```json
{
  "title": "How to read a chart",
  "theme": "paper",
  "voice_lead": 0.35,
  "voice_tail": 0.6,
  "scenes": [
    { "type": "title", "kicker": "explainer", "title": "A number only means something once you can see it move",
      "subtitle": "one frame at a time", "duration": 4.5,
      "narration": "A single number tells you almost nothing." },
    { "type": "chart", "chart": "race", "data": "data/demo_share.csv",
      "title": "Who is actually growing?", "eyebrow": "share of total",
      "source": "sample data", "duration": 12.0 }
  ]
}
```

Film keys: `title`, `theme` (`b1` | `paper` | `ink`), `voice_lead`/`voice_tail`
(seconds of air around narration), `scenes`.

### Scene types

| type | keys |
| --- | --- |
| `title` | `kicker`, `title`, `subtitle`, `size`, `duration`, `narration` |
| `bullets` | `title`, `bullets[]`, `figure` (bool), `body_size`, `accent`, `narration` |
| `b1` | `text`, `text_size`, `caption`, `pose`, `poses[]`, `side`, `size`, `align`, `accent`, `point`, `duration`, `narration` |
| `character` | legacy alias with `pose`, `poses[]`, `side`, `caption`, `size`, `zoom`, `zoom_to`, `enter`, `point`, `title`, `duration`, `narration` |
| `chart` | `chart` (`bar`/`line`/`race`), `data`, `eyebrow`, `title`, `source`, `unit`, `decimals`, `highlight`, `limit` |
| `counter` | `label`, `value`, `from`, `unit`, `decimals`, `sub`, `accent`, `narration` |
| `quote` | `text`, `attribution`, `size`, `accent`, `narration` |

`duration` is used when there is no narration, or no `--voice`.

### Character and acting

`motionlab/character.py` draws a smooth monochrome stick figure with round
glasses, a hair tuft, a big round head, a jointed mannequin torso, hollow tube
limbs, mitten hands and bean-shaped shoes on a sketchy grey shadow. Curves are
clean Catmull-Rom / Bezier splines with round caps and joins, drawn on a
3–4× supersampled layer and filtered down, so there is no shimmer or stair-step
aliasing. Feet stay planted while the hips bob. Two-bone IK uses an explicit
preferred bend direction so limbs never flip. Poses: `idle`, `point`, `wave`,
`dance`, `think`, `walk`, `talk`, `celebrate`, `react`, `run`, `cross`, `hips`.
Optional `variant` is `boy` (glasses and tufts) or `girl` (bob hair); optional
`quality` (1–6) sets the supersampling factor.

```json
{ "type": "b1", "text": "One clear idea.", "caption": "quiet captions below",
  "pose": "idle", "side": "left",
  "poses": [ {"at": 0, "pose": "idle"}, {"at": 3, "pose": "point"} ],
  "point": [0.7, 0.3], "duration": 6 }
```

`text` is hand-lettered with Caveat, underlined in an accent colour; `size` is
the figure scale, `text_size` the text size. `point` is
`[xFraction, yFraction]` of the frame. `films/b1-demo.json` shows every pose,
including `run`, `cross` and `hips`, with the paper, grid and Caveat text
treatment.

## Data

`bar` and `race` take a header row plus rows:

```csv
label,value
Alpha,42
Beta,31
```

`line` and `race` are wide: first column is the x axis (year, month, anything),
every other column is a series.

```csv
year,Alpha,Beta,Gamma
2019,38,22,15
2020,41,25,18
```

Paths in a film are resolved relative to the film file, then the repo root.
The demo CSVs are deliberately fictional (`Alpha`, `Beta`, …) — swap in real
data and fix the `source` line rather than shipping sample numbers as facts.

## Voiceover

```bash
python render.py films/b1-demo.json --voice en-US-AvaNeural
python render.py films/b1-demo.json --voice en-GB-RyanNeural --rate +8%
```

Free Microsoft Edge voices via `edge-tts`, no key. Scene length is derived from
the audio (`voice_lead` + speech + `voice_tail`), so the picture fits the
sentence instead of guessing. An `.srt` is written next to the mp4. If the TTS
endpoint is unreachable the render falls back to silence and the `duration`
values in the JSON.

## Commands

```bash
python render.py FILM                      # 1080p30, x264 crf 18
python render.py FILM --quality draft      # 540p24, fast preview
python render.py FILM --fps 60             # 60fps
python render.py FILM --only 2,4           # just those scenes, no concat
python render.py FILM --force              # ignore the cache
python render.py FILM --sheet preview.png  # contact sheet
```

## Performance

Measured on a 2-core / 3 GB machine (no GPU involved):

| output | film length | wall clock |
| --- | --- | --- |
| 540p24 draft | 45.5 s | 8.5 s |
| 1080p30 final | 34.5 s | 36.3 s |

Roughly realtime at 1080p30 on two cores, so a three-minute explainer is a
three-minute render. Colab free tier has the same 2 vCPU — its win is that it
runs while your machine is free, and it has more RAM for long films.

## Layout

```
films/       one JSON per film
data/        CSVs referenced by films
motionlab/   theme.py (look), character.py (B1 figure), draw.py, charts.py, scenes.py, film.py, audio.py
assets/      Caveat font and two CC0 SFX, credited in assets/CREDITS.md
renders/     per-scene clips + manifest (gitignored)
out/         finished mp4 + srt (gitignored)
```

Add a scene type by decorating a function with `@scene("name")` in
`motionlab/scenes.py`; it receives a `Frame` with `img`, `d`, `theme`, `t`,
`duration`, `W`, `H`, and `px()`/`font()`/`wrap()` helpers that scale with
output height.

## Troubleshooting

- **Text looks small in the preview** — the contact sheet is 540p; final is
  1080p. Judge layout, not size.
- **Wrong palette** — `"theme": "b1"` for line art, `"paper"`/`"ink"` for the older charts.
- **A scene did not re-render** — the cache key includes the scene JSON and
  output settings. `--force` clears it.
- **`ffmpeg: command not found`** — `apt-get install -y ffmpeg` (Colab has it).
- **Fonts differ on another machine** — drop `.ttf` files in `assets/fonts/`;
  they take priority over system fonts.

MIT licensed. Bundled font and SFX keep their own licences — see
`assets/CREDITS.md`.
