"""Optional narration: free Microsoft Edge voices, no API key.

Voiceover is used to *derive* scene length, so the picture always fits the
speech instead of guessing. If TTS is unavailable the renderer silently falls
back to the durations written in the film JSON.
"""

from __future__ import annotations

import asyncio
import concurrent.futures
import subprocess
from pathlib import Path

FFMPEG = "ffmpeg"
FFPROBE = "ffprobe"


def probe(path: Path | None) -> float:
    """Duration in seconds, or 0 if the file is missing/unreadable."""
    if not path or not Path(path).exists():
        return 0.0
    try:
        out = subprocess.run(
            [FFPROBE, "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", str(path)],
            capture_output=True, text=True, check=True,
        )
        return float((out.stdout or "0").strip() or 0)
    except (subprocess.CalledProcessError, ValueError, FileNotFoundError):
        return 0.0


def _run(coro):
    try:
        return asyncio.run(coro)
    except RuntimeError:
        # already inside a running loop (some notebook kernels)
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(asyncio.run, coro).result()


def synth(text: str, voice: str, out_path: Path, rate: str = "+0%") -> bool:
    try:
        import edge_tts
    except ImportError:
        print("  ! edge-tts not installed (pip install edge-tts) — rendering silent")
        return False

    async def go():
        communicate = edge_tts.Communicate(text, voice, rate=rate)
        await communicate.save(str(out_path))

    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        _run(go())
    except Exception as exc:  # network, throttling, unknown voice
        print(f"  ! voice failed ({type(exc).__name__}: {exc}) — rendering silent")
        return False
    return probe(out_path) > 0.05


def build_track(clips: list[tuple[Path | None, float]], out_wav: Path, workdir: Path) -> Path | None:
    """Pad each scene's narration to its scene length and glue them into one wav."""
    if not any(c[0] for c in clips):
        return None
    workdir.mkdir(parents=True, exist_ok=True)
    parts: list[Path] = []
    for i, (path, duration) in enumerate(clips):
        part = workdir / f"part{i:03d}.wav"
        if path:
            cmd = [FFMPEG, "-y", "-v", "error", "-i", str(path),
                   "-af", f"aresample=48000,apad,atrim=0:{duration:.3f}",
                   "-ac", "1", "-ar", "48000", str(part)]
        else:
            cmd = [FFMPEG, "-y", "-v", "error", "-f", "lavfi",
                   "-i", "anullsrc=r=48000:cl=mono", "-t", f"{duration:.3f}",
                   "-ac", "1", str(part)]
        subprocess.run(cmd, check=True)
        parts.append(part)

    listing = workdir / "audio_list.txt"
    listing.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in parts))
    subprocess.run([FFMPEG, "-y", "-v", "error", "-f", "concat", "-safe", "0",
                    "-i", str(listing), "-c:a", "pcm_s16le", str(out_wav)], check=True)
    return out_wav
