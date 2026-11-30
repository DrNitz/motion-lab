"""Film loading and the render pipeline.

A film is a JSON file listing scenes. Each scene becomes its own mp4 clip so a
dropped Colab session only costs one scene; clips are concatenated at the end.
A manifest keyed by scene content makes re-runs skip finished work.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw

from . import audio
from .draw import smooth
from .scenes import Frame, background_for, render_frame
from .theme import get_theme, rgb

QUALITY = {
    "draft": {"width": 960, "height": 540, "fps": 24, "crf": 27, "preset": "veryfast"},
    "final": {"width": 1920, "height": 1080, "fps": 30, "crf": 18, "preset": "medium"},
}


class FilmError(Exception):
    pass


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (text or "film").lower()).strip("-") or "film"


def load_film(path: str | Path) -> tuple[dict, Path]:
    path = Path(path)
    if not path.exists():
        raise FilmError(f"film not found: {path}")
    try:
        film = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise FilmError(f"{path} is not valid JSON: {exc}") from exc
    scenes = film.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        raise FilmError(f"{path} has no 'scenes' list")
    return film, path.parent


def plan(film: dict, workdir: Path, voice: str, rate: str) -> list[dict]:
    scenes = [dict(s) for s in film["scenes"]]
    lead = float(film.get("voice_lead", 0.35))
    tail = float(film.get("voice_tail", 0.65))
    for i, scene in enumerate(scenes):
        scene["_audio"] = None
        declared = float(scene.get("duration", 0) or 0)
        if voice and scene.get("narration"):
            target = workdir / "voice" / f"{i:02d}.mp3"
            if not (target.exists() and audio.probe(target) > 0.05):
                if not audio.synth(scene["narration"], voice, target, rate):
                    target = None
            if target is not None and audio.probe(target) > 0.05:
                scene["_audio"] = target
                scene["duration"] = round(audio.probe(target) + lead + tail, 3)
                continue
        scene["duration"] = declared if declared > 0 else 4.0
    return scenes


def _hash(film: dict, scene: dict, quality: dict, index: int) -> str:
    payload = {
        "title": film.get("title"),
        "index": index,
        "scene": {k: v for k, v in scene.items() if not k.startswith("_")},
        "quality": quality,
    }
    blob = json.dumps(payload, sort_keys=True, default=str)
    return hashlib.sha1(blob.encode()).hexdigest()[:16]


def _bar(done: int, total: int, label: str) -> None:
    width = 24
    filled = int(width * done / max(1, total))
    sys.stdout.write(f"\r  [{'#' * filled}{'.' * (width - filled)}] {label:<24} {done}/{total}")
    sys.stdout.flush()


def render_clip(film: dict, scene: dict, index: int, path: Path, quality: dict,
                theme, film_base: Path) -> None:
    W, H, fps = quality["width"], quality["height"], quality["fps"]
    duration = float(scene["duration"])
    frames = max(1, int(round(duration * fps)))
    bg = background_for(theme, W, H)
    flat = Image.new("RGB", (W, H), rgb(theme.bg))

    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps),
        "-i", "-", "-an", "-c:v", "libx264", "-preset", quality["preset"],
        "-crf", str(quality["crf"]), "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    fade = min(0.28, duration / 3)
    try:
        for i in range(frames):
            t = i / fps
            img = bg.copy()
            d = ImageDraw.Draw(img)
            frame = Frame(img=img, d=d, theme=theme, scene=scene, film=film,
                          t=t, duration=duration, W=W, H=H, film_base=film_base)
            render_frame(frame)
            alpha = min(smooth(t / fade), smooth((duration - t) / fade)) if fade > 0 else 1.0
            if alpha < 1.0:
                img = Image.blend(flat, img, alpha)
            proc.stdin.write(img.tobytes())
    except Exception:
        proc.kill()
        raise
    finally:
        try:
            proc.stdin.close()
        except BrokenPipeError:
            pass
    if proc.wait() != 0:
        raise FilmError(f"ffmpeg failed while writing {path.name}")


def concat(clips: list[Path], out: Path) -> None:
    listing = out.with_suffix(".concat.txt")
    listing.write_text("".join(f"file '{c.resolve().as_posix()}'\n" for c in clips))
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
         "-f", "concat", "-safe", "0", "-i", str(listing),
         "-c", "copy", "-movflags", "+faststart", str(out)],
        check=True,
    )
    listing.unlink(missing_ok=True)


def mux(video: Path, track: Path, out: Path) -> None:
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
         "-i", str(video), "-i", str(track),
         "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
         "-shortest", "-movflags", "+faststart", str(out)],
        check=True,
    )


def _stamp(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_srt(scenes: list[dict], out: Path) -> None:
    cues, clock, n = [], 0.0, 1
    for scene in scenes:
        dur = float(scene["duration"])
        text = (scene.get("narration") or "").strip()
        if text:
            cues.append(f"{n}\n{_stamp(clock + 0.1)} --> {_stamp(clock + dur - 0.1)}\n{text}\n")
            n += 1
        clock += dur
    if cues:
        out.write_text("\n".join(cues), encoding="utf-8")


def make_sheet(film: dict, scenes: list[dict], out: Path, film_base: Path, cols: int = 2) -> None:
    q = QUALITY["draft"]
    W, H = q["width"], q["height"]
    theme = get_theme(film.get("theme"))
    bg = background_for(theme, W, H)
    rows = math.ceil(len(scenes) / cols)
    sheet = Image.new("RGB", (W * cols, H * rows), rgb(theme.bg))
    for i, scene in enumerate(scenes):
        img = bg.copy()
        d = ImageDraw.Draw(img)
        frame = Frame(img=img, d=d, theme=theme, scene=scene, film=film,
                      t=float(scene["duration"]) * 0.62, duration=float(scene["duration"]),
                      W=W, H=H, film_base=film_base)
        render_frame(frame)
        sheet.paste(img, ((i % cols) * W, (i // cols) * H))
    sheet.save(out)


def render_film(film_path, out=None, quality="final", voice="", rate="+0%",
                only=None, force=False, sheet=None, width=None, height=None,
                fps=None) -> Path | None:
    film, film_base = load_film(film_path)
    q = dict(QUALITY.get(quality, QUALITY["final"]))
    if width:
        q["width"] = int(width)
        q["height"] = int(height or round(int(width) * 9 / 16))
    if height and not width:
        q["height"] = int(height)
        q["width"] = int(round(int(height) * 16 / 9))
    if fps:
        q["fps"] = int(fps)
    q["width"] -= q["width"] % 2
    q["height"] -= q["height"] % 2

    theme = get_theme(film.get("theme"))
    base = Path("renders") / slug(film.get("title") or Path(film_path).stem)
    base.mkdir(parents=True, exist_ok=True)

    scenes = plan(film, base, voice, rate)
    total = sum(float(s["duration"]) for s in scenes)
    out = Path(out) if out else Path("out") / f"{Path(film_path).stem}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)

    print(f"\n  {film.get('title', 'untitled')}")
    print(f"  {len(scenes)} scenes · {total:.1f}s · {q['width']}x{q['height']} @ {q['fps']}fps · {quality}")
    print(f"  voice: {voice or 'none'}\n")

    manifest_path = base / "manifest.json"
    manifest = {}
    if manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text())
        except json.JSONDecodeError:
            manifest = {}

    wanted = set(range(len(scenes)))
    if only:
        wanted = {int(x) for x in str(only).replace(" ", "").split(",") if x != ""}

    tag = f"{q['width']}x{q['height']}-{q['fps']}fps"
    clips: list[Path] = []
    started = time.time()
    for i, scene in enumerate(scenes):
        clip = base / f"{i:02d}-{slug(scene.get('type', 'scene'))}-{tag}.mp4"
        key = f"{Path(film_path).stem}:{i}:{_hash(film, scene, q, i)}"
        done = (not force) and clip.exists() and manifest.get(key) == clip.name
        if i not in wanted:
            if clip.exists():
                clips.append(clip)
            continue
        if done:
            print(f"  [{i + 1}/{len(scenes)}] {scene.get('type', 'scene'):<8} {scene['duration']:>6.1f}s  cached")
            clips.append(clip)
            continue
        _bar(i, len(scenes), f"{scene.get('type', 'scene')} {scene['duration']:.1f}s")
        render_clip(film, scene, i, clip, q, theme, film_base)
        manifest[key] = clip.name
        manifest_path.write_text(json.dumps(manifest, indent=2))
        clips.append(clip)
    sys.stdout.write("\n")

    if only:
        print(f"  rendered {len(wanted)} scene(s) in {time.time() - started:.1f}s")
        for i in sorted(wanted):
            name = f"{i:02d}-{slug(scenes[i].get('type', 'scene'))}-{tag}.mp4"
            print(f"    {base / name}")
        return None

    clips = [base / f"{i:02d}-{slug(s.get('type', 'scene'))}-{tag}.mp4"
             for i, s in enumerate(scenes)]
    missing = [c.name for c in clips if not c.exists() or c.stat().st_size == 0]
    if missing:
        print(f"  ! {len(missing)} clip(s) not rendered yet: {', '.join(missing)}")
        print(f"  finished clips are in {base}")
        return None

    full = base / "full.mp4"
    concat(clips, full)

    track = audio.build_track(
        [(s.get("_audio"), float(s["duration"])) for s in scenes],
        base / "voice" / "track.wav", base / "voice",
    )
    if track:
        mux(full, track, out)
    else:
        shutil.move(str(full), str(out))

    write_srt(scenes, out.with_suffix(".srt"))
    if sheet:
        make_sheet(film, scenes, Path(sheet), film_base)

    size = out.stat().st_size / 1e6
    print(f"\n  -> {out}  ({audio.probe(out):.1f}s, {size:.1f} MB)")
    if track:
        print(f"  -> {out.with_suffix('.srt')}")
    print(f"  render time {time.time() - started:.1f}s\n")
    return out
