#!/usr/bin/env python3
"""Render a motion-lab film to mp4.

    python render.py films/smoke.json
    python render.py films/explainer.json --quality draft
    python render.py films/explainer.json --only 2,4
    python render.py films/explainer.json --voice en-US-AvaNeural
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from motionlab.film import FilmError, render_film  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="render.py",
        description="Render a 2D motion-graphics film from a JSON scene list.",
    )
    parser.add_argument("film", help="path to a film JSON, e.g. films/explainer.json")
    parser.add_argument("--out", help="output mp4 (default: out/<film-stem>.mp4)")
    parser.add_argument("--quality", default="final", choices=["draft", "final"],
                        help="draft = 540p/24fps, final = 1080p/30fps")
    parser.add_argument("--width", type=int, help="override output width")
    parser.add_argument("--height", type=int, help="override output height")
    parser.add_argument("--fps", type=int, help="override frame rate")
    parser.add_argument("--only", help="comma separated scene indices to render")
    parser.add_argument("--voice", default="", help="edge-tts voice, e.g. en-US-AvaNeural")
    parser.add_argument("--rate", default="+0%", help="speech rate, e.g. +8%%")
    parser.add_argument("--sheet", help="write a contact sheet PNG of all scenes")
    parser.add_argument("--force", action="store_true", help="ignore the render cache")
    args = parser.parse_args(argv)

    try:
        render_film(
            args.film,
            out=args.out,
            quality=args.quality,
            voice=args.voice,
            rate=args.rate,
            only=args.only,
            force=args.force,
            sheet=args.sheet,
            width=args.width,
            height=args.height,
            fps=args.fps,
        )
    except FilmError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\ninterrupted", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
