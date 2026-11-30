#!/usr/bin/env python3
"""Build contact and motion sheets from a rendered pilot video."""

from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def ffprobe_info(video: Path) -> str:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration:stream=codec_type,width,height,r_frame_rate",
         "-of", "default=nw=1", str(video)],
        capture_output=True, text=True,
    )
    return out.stdout or "(ffprobe failed)"


def grab(video: Path, seconds: float, dest: Path, width: int = 640) -> None:
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-ss", f"{seconds:.3f}",
         "-i", str(video), "-frames:v", "1", "-vf", f"scale={width}:-1", str(dest)],
        check=True,
    )


def font(size: int):
    for path in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                 "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"):
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--script", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--label", required=True)
    args = ap.parse_args()

    video, script_path, out_dir = Path(args.video), Path(args.script), Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    beats = json.loads(script_path.read_text())["beats"]

    tile_w, tile_h, bar_h = 640, 360, 58
    contact = Image.new("RGB", (tile_w * 2, (tile_h + bar_h) * 3), (253, 253, 252))
    motion = Image.new("RGB", (tile_w * 2, (tile_h + bar_h) * 3), (253, 253, 252))
    dc, dm = ImageDraw.Draw(contact), ImageDraw.Draw(motion)
    f = font(22)

    clock = 0.0
    with tempfile.TemporaryDirectory() as tmp:
        tmpdir = Path(tmp)
        for i, beat in enumerate(beats):
            dur = float(beat["duration"])
            mid = clock + dur * 0.6
            early = clock + dur * 0.25
            late = clock + dur * 0.80
            col, row = i % 2, i // 2
            x, y = col * tile_w, row * (tile_h + bar_h)

            for sheet, draw, seconds in (
                (contact, dc, mid),
                (motion, dm, early),
            ):
                frame_path = tmpdir / f"{sheet.mode}_{i}.png"
                grab(video, seconds, frame_path, tile_w)
                frame = Image.open(frame_path).convert("RGB")
                sheet.paste(frame, (x, y))
                draw.rectangle([x, y + tile_h, x + tile_w, y + tile_h + bar_h],
                               fill=(245, 245, 244))
                draw.text((x + 12, y + tile_h + 8), beat["name"].upper(),
                          font=f, fill=(30, 34, 40))
                draw.text((x + 12, y + tile_h + 32), beat["caption"],
                          font=font(16), fill=(90, 96, 104))
            # second motion frame for the same beat, on the right half of motion sheet
            frame_path = tmpdir / f"mlate_{i}.png"
            grab(video, late, frame_path, tile_w)
            motion.paste(Image.open(frame_path).convert("RGB"), (x + tile_w, y))
            dm.rectangle([x + tile_w, y + tile_h, x + 2 * tile_w, y + tile_h + bar_h],
                         fill=(245, 245, 244))
            dm.text((x + tile_w + 12, y + tile_h + 8), f"{beat['name']} · later",
                    font=f, fill=(30, 34, 40))
            clock += dur

    contact.save(out_dir / "contact.png")
    motion.save(out_dir / "motion.png")
    (out_dir / "probe.txt").write_text(
        f"engine: {args.label}\n{ffprobe_info(video)}\n"
    )
    print(f"wrote {out_dir / 'contact.png'} and {out_dir / 'motion.png'}")


if __name__ == "__main__":
    main()
