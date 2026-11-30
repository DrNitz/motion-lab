#!/usr/bin/env python3
"""Generate the Rive RML pilot scene from the shared beat script.

Keep this generated file in git so reviewers can read the RML diff. Run:
    python pilot/rive/generate_rml.py
"""

from __future__ import annotations

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FPS = 60

INK = "FF1D1D24"
SKIN = "FFD9A077"
CLOTH = "FFF7F5F0"
GOLD = "FFD4AF37"

PARTS = [
    ("1:1", "head", "Ellipse", 960, 300, 120, 130, SKIN),
    ("1:2", "hair1", "Triangle", 920, 238, 52, 46, INK),
    ("1:3", "hair2", "Triangle", 960, 226, 56, 54, INK),
    ("1:4", "hair3", "Triangle", 1002, 240, 52, 44, INK),
    ("1:5", "eyeL", "Ellipse", 925, 292, 13, 17, INK),
    ("1:6", "eyeR", "Ellipse", 995, 292, 13, 17, INK),
    ("1:7", "mouth", "Ellipse", 960, 330, 38, 16, INK),
    ("1:8", "torso", "Rectangle", 960, 505, 104, 190, SKIN),
    ("1:9", "pelvis", "Ellipse", 960, 625, 132, 58, CLOTH),
    ("1:10", "band", "Rectangle", 960, 610, 132, 10, GOLD),
    ("1:11", "armL", "Rectangle", 880, 490, 18, 150, INK),
    ("1:12", "armR", "Rectangle", 1040, 490, 18, 150, INK),
    ("1:13", "handL", "Ellipse", 880, 570, 30, 24, SKIN),
    ("1:14", "handR", "Ellipse", 1040, 570, 30, 24, SKIN),
    ("1:15", "legL", "Rectangle", 910, 770, 20, 190, INK),
    ("1:16", "legR", "Rectangle", 1010, 770, 20, 190, INK),
    ("1:17", "footL", "Ellipse", 900, 870, 58, 22, CLOTH),
    ("1:18", "footR", "Ellipse", 1020, 870, 58, 22, CLOTH),
    # Rive draws later siblings behind earlier ones, so the paper goes last.
    ("2:1", "bg", "Rectangle", 960, 540, 1920, 1080, "FFFDFDFC"),
]
BASE = {name: (x, y) for _id, name, _t, x, y, _w, _h, _c in PARTS}


def deg(v: float) -> float:
    return round(math.radians(v), 5)


def pose(name: str, t: float, beat: str) -> dict[str, float]:
    """Return animated properties for one part at time t."""
    bx, by = BASE[name]
    if beat == "idle":
        breath = math.sin(t * 2.3)
        if name in ("head", "eyeL", "eyeR", "mouth"):
            return {"y": by - breath * 2}
        if name == "torso":
            return {"y": by - breath * 1.5}
        return {}
    if beat == "point":
        if name in ("head", "eyeL", "eyeR", "mouth"):
            return {"x": bx + 8, "y": by - 4}
        if name == "torso":
            return {"x": bx + 6, "rotation": deg(6)}
        if name == "armR":
            return {"rotation": deg(-72), "x": bx + 10}
        if name == "handR":
            return {"x": bx + 96, "y": by - 70}
        if name == "armL":
            return {"rotation": deg(10)}
        return {}
    if beat == "wave":
        sw = math.sin(t * 7.5)
        if name in ("head", "eyeL", "eyeR", "mouth"):
            return {"x": bx - 4, "y": by - 2, "rotation": deg(5)}
        if name == "torso":
            return {"rotation": deg(-3)}
        if name == "armR":
            return {"rotation": deg(-140 + sw * 16)}
        if name == "handR":
            return {"x": bx + 40 + sw * 18, "y": by - 90}
        if name == "armL":
            return {"rotation": deg(10)}
        return {}
    if beat == "dance":
        sw, bo = math.sin(t * 5.2), abs(math.sin(t * 5.2))
        if name in ("head", "eyeL", "eyeR", "mouth"):
            return {"x": sw * 8, "y": by - bo * 10, "rotation": deg(sw * 7)}
        if name == "torso":
            return {"x": sw * 8, "y": by - bo * 8, "rotation": deg(-sw * 6)}
        if name == "armL":
            return {"rotation": deg(150 + sw * 12)}
        if name == "armR":
            return {"rotation": deg(-150 + sw * 12)}
        if name == "handL":
            return {"x": bx - sw * 20, "y": by - bo * 20}
        if name == "handR":
            return {"x": bx + sw * 20, "y": by - bo * 20}
        if name in ("legL", "legR", "footL", "footR"):
            return {"y": by - bo * 6}
        return {}
    # celebrate
    bo = abs(math.sin(t * 5.8))
    if name in ("head", "eyeL", "eyeR", "mouth"):
        return {"y": by - bo * 12}
    if name == "torso":
        return {"y": by - bo * 10}
    if name == "armL":
        return {"rotation": deg(160)}
    if name == "armR":
        return {"rotation": deg(-160)}
    if name in ("handL", "handR"):
        return {"y": by - bo * 18}
    if name in ("legL", "legR", "footL", "footR"):
        return {"y": by - bo * 4}
    return {}


def main() -> None:
    beats = json.loads((ROOT / "pilot/shared/script.json").read_text())["beats"]
    times: list[tuple[float, str]] = [(0.0, beats[0]["name"])]
    clock = 0.0
    for beat in beats:
        dur = float(beat["duration"])
        for offset in (0.5, dur):
            times.append((clock + offset, beat["name"]))
        clock += dur
    frames = sorted({(round(t * FPS), t, beat) for t, beat in times})

    lines = ['<Rive version="1" kind="fragment">',
             '  <Artboard id="0:1" name="Pilot" width="1920" height="1080" defaultStateMachineId="0:99">']
    for pid, name, kind, x, y, w, h, color in PARTS:
        lines.append(f'    <Shape id="{pid}" name="{name}" x="{x}" y="{y}">')
        lines.append(f'      <{kind} name="{name}_geo" width="{w}" height="{h}" originX="0.5" originY="0.5"/>')
        lines.append('      <Fill name="Fill">')
        lines.append(f'        <SolidColor colorValue="{color}"/>')
        lines.append('      </Fill>')
        lines.append('    </Shape>')

    lines.append('    <LinearAnimation id="0:6" name="Pilot" duration="600" loopValue="loop">')
    for pid, name, _kind, x, y, _w, _h, _c in PARTS:
        keys: dict[str, list[tuple[int, float]]] = {}
        for frame, t, beat in frames:
            values = pose(name, t, beat)
            values.setdefault("x", x)
            values.setdefault("y", y)
            values.setdefault("rotation", 0.0)
            for prop, value in values.items():
                keys.setdefault(prop, []).append((frame, value))
        if not keys:
            continue
        lines.append(f'      <KeyedObject objectId="{pid}">')
        for prop, pairs in keys.items():
            lines.append(f'        <KeyedProperty property="{prop}">')
            for frame, value in pairs:
                lines.append(
                    f'          <KeyFrameDouble value="{round(value, 5)}" '
                    f'frame="{frame}" interpolationType="linear"/>'
                )
            lines.append('        </KeyedProperty>')
        lines.append('      </KeyedObject>')
    lines.append('    </LinearAnimation>')

    lines.append('    <StateMachine name="Play" id="0:99">')
    lines.append('      <StateMachineLayer name="Layer" id="0:98">')
    lines.append('        <EntryState>')
    lines.append('          <StateTransition stateToId="0:97"/>')
    lines.append('        </EntryState>')
    lines.append('        <AnimationState id="0:97" animationId="0:6"/>')
    lines.append('      </StateMachineLayer>')
    lines.append('    </StateMachine>')
    lines.append('  </Artboard>')
    lines.append('</Rive>')

    out = Path(__file__).with_name("scene.rml")
    out.write_text("\n".join(lines) + "\n")
    print(f"wrote {out} ({len(lines)} lines)")


if __name__ == "__main__":
    main()
