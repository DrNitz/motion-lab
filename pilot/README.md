# Pilot: Rive vs Remotion

A side-by-side test of two ways to animate the stickman when an AI writes all
the code. Both engines render the same ten-second, five-beat script from
`shared/script.json`.

Nothing here touches the main pipeline (`films/`, `motionlab/`, `render.yml`).

## Run it

Push anything under `pilot/`, or use **Actions → Pilot render → Run workflow**.
Two parallel jobs render:

| Job | Engine | Output artifact |
| --- | --- | --- |
| `rive` | Rive CLI, RML scene, headless screenshots → ffmpeg | `pilot-rive` |
| `remotion` | Remotion + React/SVG, `npx remotion render` | `pilot-remotion` |

Each artifact contains `contact.png` (one frame per beat), `motion.png` (two
frames per beat), `probe.txt` and the engine's own logs.

## Files

```
pilot/
  shared/script.json       beats, text, captions
  shared/make_sheet.py     contact + motion sheet generator
  rive/generate_rml.py     writes scene.rml from the shared script
  rive/scene.rml           generated Rive scene (committed for review)
  rive/rive.yaml           project config (main artboard: Pilot)
  remotion/                React/TypeScript Remotion project
```

## What to compare

1. Which character looks nicer and moves better.
2. Any splash/watermark in the frames (a free Rive publish adds one; check the
   CLI-rendered frames).
3. Compile reliability: see `verify.json` and `inspect.json` for Rive.
4. Render time and file size (`probe.txt`).

## Follow-ups

- If Rive wins but full-length capture is too slow, switch its frame capture to
  the Rive web runtime driven by Playwright (one browser, many frames).
- If Rive frames show a splash screen, Remotion wins the zero-watermark rule.
