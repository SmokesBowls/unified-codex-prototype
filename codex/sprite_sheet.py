"""Character sprite sheets -> animations, from Aseprite's own export (contract engain.sprite_animation.v1).

Input: a sheet PNG and the JSON Aseprite exported with it (same stem, `<stem>.json`): `--data <stem>.json
--format json-hash|json-array --list-tags --list-slices`, any sheet type (horizontal strip, rows, columns, packed),
trimmed or not. Every frame's rectangle, offset and duration comes from that JSON, and every animation from its
frame tags. Nothing is inferred from the picture: a sheet without tags gets no animations (needs_tags), never
guessed ranges.

When there is no tag in the export (or no export at all), the owner may write the ranges beside the PNG in
`<stem>.tags.json`:
    {"frameTags": [{"name": "walk_right", "from": 0, "to": 7, "direction": "forward"}, ...],
     "frame_size": [96, 96], "duration_ms": 100}
frame_size and duration_ms are only for a PNG with no Aseprite JSON: frames are then the grid cells left to right,
top to bottom, and the image must divide into them exactly. Tags in both places are refused (which one is meant?).

Animations are named by their tag, as the artist wrote it in Aseprite: `<action>` or `<action>_<facing>`, words
joined by `_` or `-` (walk_right, walk_south-east, idle, attack). A facing is screen-relative (down, up, left, right,
down_left ...) or a compass point (south = towards the camera, north, east, west, south-east ...); FACING_NAMES maps
both to one canonical facing. A tag that names only a facing ("south-east") is refused: its action is unknown. The
presenter picks the action at the facing, mirrors right for left (and back) when only one side is drawn, then falls
back to the action alone. Tag direction (forward, reverse, pingpong, pingpong_reverse) is expanded
into the frame sequence; repeat "0" or absent loops, any other count plays once.

Ground anchor: the pivot of a slice named "anchor" (Aseprite's slice pivot, in frame pixels), else the bottom centre
of the frame. Every frame has the same frame size (Aseprite's sourceSize), so trimmed frames keep that anchor and one
uniform scale fits them all.

    python3 -m codex.sprite_sheet <sheet.png> [--json]     check a sheet: summary (or the whole description)
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys

CONTRACT = "engain.sprite_animation.v1"
FACINGS = ("down", "up", "left", "right", "down_left", "down_right", "up_left", "up_right")
# Every spelling of a facing in a tag (after '-' -> '_') -> its canonical facing. Compass: south faces the camera.
FACING_NAMES = {**{f: f for f in FACINGS}, "south": "down", "north": "up", "east": "right", "west": "left",
                "south_east": "down_right", "south_west": "down_left", "north_east": "up_right", "north_west": "up_left"}
DIRECTIONS = ("forward", "reverse", "pingpong", "pingpong_reverse")
ANCHOR_SLICE = "anchor"
MAX_FRAMES = 4096
MAX_DATA_BYTES = 4 * 1024 * 1024
_TAG_NAME = re.compile(r"^[a-z][a-z0-9]*(?:[_-][a-z0-9]+)*$")


class SpriteSheetError(ValueError):
    pass


def _sha256(path: str) -> str:
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def _png_size(path: str) -> tuple[int, int]:
    with open(path, "rb") as fh:
        head = fh.read(24)
    if len(head) < 24 or head[:8] != b"\x89PNG\r\n\x1a\n" or head[12:16] != b"IHDR":
        raise SpriteSheetError(f"{path}: not a PNG")
    return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")


def _load_json(path: str) -> dict:
    if os.path.getsize(path) > MAX_DATA_BYTES:
        raise SpriteSheetError(f"{path}: over {MAX_DATA_BYTES} bytes")
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SpriteSheetError(f"{path}: not JSON ({exc})") from exc
    if not isinstance(data, dict):
        raise SpriteSheetError(f"{path}: not a JSON object")
    return data


def _int(v, what: str, minimum: int = 0) -> int:
    if isinstance(v, bool) or not isinstance(v, int) or v < minimum:
        raise SpriteSheetError(f"{what} must be an integer >= {minimum}, got {v!r}")
    return v


def _rect(d, what: str) -> tuple[int, int, int, int]:
    if not isinstance(d, dict):
        raise SpriteSheetError(f"{what} must be an object")
    return (_int(d.get("x"), f"{what}.x"), _int(d.get("y"), f"{what}.y"),
            _int(d.get("w"), f"{what}.w", 1), _int(d.get("h"), f"{what}.h", 1))


def _aseprite_frames(data: dict, image_w: int, image_h: int) -> tuple[list[dict], tuple[int, int]]:
    raw = data.get("frames")
    entries = list(raw.values()) if isinstance(raw, dict) else raw   # json-hash keeps Aseprite's frame order
    if not isinstance(entries, list) or not entries:
        raise SpriteSheetError("the Aseprite JSON lists no frames")
    if len(entries) > MAX_FRAMES:
        raise SpriteSheetError(f"{len(entries)} frames; at most {MAX_FRAMES}")
    frames, size = [], None
    for i, e in enumerate(entries):
        where = f"frame {i}"
        if not isinstance(e, dict):
            raise SpriteSheetError(f"{where} must be an object")
        if e.get("rotated"):
            raise SpriteSheetError(f"{where} is rotated in the sheet; export without rotation")
        x, y, w, h = _rect(e.get("frame"), f"{where}.frame")
        if x + w > image_w or y + h > image_h:
            raise SpriteSheetError(f"{where} ({x},{y} {w}x{h}) lies outside the {image_w}x{image_h} sheet")
        src = e.get("sourceSize") or {"w": w, "h": h}
        fw, fh = _int(src.get("w"), f"{where}.sourceSize.w", 1), _int(src.get("h"), f"{where}.sourceSize.h", 1)
        if size is None:
            size = (fw, fh)
        elif (fw, fh) != size:
            raise SpriteSheetError(f"{where} is {fw}x{fh}, frame 0 is {size[0]}x{size[1]}: every frame of one "
                                   "character must have the same size (one scale, one ground anchor)")
        ox, oy, sw, sh = _rect(e.get("spriteSourceSize") or {"x": 0, "y": 0, "w": w, "h": h}, f"{where}.spriteSourceSize")
        if (sw, sh) != (w, h) or ox + w > fw or oy + h > fh:
            raise SpriteSheetError(f"{where}: its trimmed rectangle does not fit its {fw}x{fh} frame")
        frames.append({"rect": [x, y, w, h], "offset": [ox, oy],
                       "duration_ms": _int(e.get("duration"), f"{where}.duration", 1)})
    return frames, size


def _grid_frames(ranges: dict, image_w: int, image_h: int) -> tuple[list[dict], tuple[int, int]]:
    fs, dur = ranges.get("frame_size"), ranges.get("duration_ms")
    if not (isinstance(fs, list) and len(fs) == 2):
        raise SpriteSheetError("with no Aseprite JSON, the ranges file must give frame_size [w, h]")
    fw, fh = _int(fs[0], "frame_size[0]", 1), _int(fs[1], "frame_size[1]", 1)
    dur = _int(dur, "duration_ms", 1)
    if image_w % fw or image_h % fh:
        raise SpriteSheetError(f"the {image_w}x{image_h} sheet does not divide into {fw}x{fh} frames")
    cols, rows = image_w // fw, image_h // fh
    if cols * rows > MAX_FRAMES:
        raise SpriteSheetError(f"{cols * rows} frames; at most {MAX_FRAMES}")
    return ([{"rect": [c * fw, r * fh, fw, fh], "offset": [0, 0], "duration_ms": dur}
             for r in range(rows) for c in range(cols)], (fw, fh))


def _sequence(start: int, end: int, direction: str) -> list[int]:
    fwd = list(range(start, end + 1))
    if direction == "forward":
        return fwd
    if direction == "reverse":
        return fwd[::-1]
    if direction == "pingpong":
        return fwd + fwd[-2:0:-1]
    return fwd[::-1] + fwd[1:-1]          # pingpong_reverse


def _animations(tags: list, frame_count: int) -> list[dict]:
    if not isinstance(tags, list):
        raise SpriteSheetError("frameTags must be a list")
    out, seen = [], set()
    for i, t in enumerate(tags):
        if not isinstance(t, dict):
            raise SpriteSheetError(f"tag {i} must be an object")
        name = t.get("name")
        if not isinstance(name, str) or not _TAG_NAME.fullmatch(name):
            raise SpriteSheetError(f"tag {i} name {name!r}: use lowercase words joined by _ or - (e.g. walk_right)")
        if name in seen:
            raise SpriteSheetError(f"tag {name!r} appears twice")
        seen.add(name)
        start, end = _int(t.get("from"), f"tag {name}.from"), _int(t.get("to"), f"tag {name}.to")
        if start > end or end >= frame_count:
            raise SpriteSheetError(f"tag {name} covers frames {start}..{end}; the sheet has frames 0..{frame_count - 1}")
        direction = t.get("direction", "forward")
        if direction not in DIRECTIONS:
            raise SpriteSheetError(f"tag {name} direction {direction!r}; one of {list(DIRECTIONS)}")
        repeat = t.get("repeat", "0")
        if isinstance(repeat, str) and repeat.isdigit():
            repeat = int(repeat)
        repeat = _int(repeat, f"tag {name}.repeat")
        words = name.replace("-", "_")
        if words in FACING_NAMES:
            raise SpriteSheetError(f"tag {name!r} names only a facing, not what the character does: name the action "
                                   f"too in Aseprite (e.g. walk_{name}, idle_{name})")
        action, facing = words, None
        for f in sorted(FACING_NAMES, key=len, reverse=True):
            if words.endswith("_" + f):
                action, facing = words[: -len(f) - 1], FACING_NAMES[f]
                break
        if any(a["action"] == action and a["facing"] == facing for a in out):
            raise SpriteSheetError(f"tag {name!r} is a second {action}" + (f" facing {facing}" if facing else "")
                                   + "; keep one")
        out.append({"name": name, "action": action, "facing": facing, "from": start, "to": end,
                    "direction": direction, "loop": repeat == 0, "frames": _sequence(start, end, direction)})
    return out


def _anchor(data: dict | None, size: tuple[int, int]) -> tuple[list[float], str]:
    for s in ((data or {}).get("meta") or {}).get("slices") or []:
        if isinstance(s, dict) and s.get("name") == ANCHOR_SLICE:
            keys = s.get("keys") or []
            pivot = keys[0].get("pivot") if keys and isinstance(keys[0], dict) else None
            bounds = keys[0].get("bounds") if keys and isinstance(keys[0], dict) else None
            if not isinstance(pivot, dict) or not isinstance(bounds, dict):
                raise SpriteSheetError(f"slice {ANCHOR_SLICE!r} has no pivot; set its pivot in Aseprite")
            ax = _int(bounds.get("x"), "anchor bounds.x") + _int(pivot.get("x"), "anchor pivot.x")
            ay = _int(bounds.get("y"), "anchor bounds.y") + _int(pivot.get("y"), "anchor pivot.y")
            if ax > size[0] or ay > size[1]:
                raise SpriteSheetError(f"anchor pivot ({ax}, {ay}) lies outside the {size[0]}x{size[1]} frame")
            return [float(ax), float(ay)], f"slice:{ANCHOR_SLICE}"
    return [size[0] / 2.0, float(size[1])], "frame_bottom_center"


def read(png: str) -> dict:
    """The sheet's animation description. SpriteSheetError when the sheet or its metadata is invalid."""
    if not os.path.isfile(png):
        raise SpriteSheetError(f"{png}: not found")
    stem = os.path.splitext(png)[0]
    data_path, tags_path = stem + ".json", stem + ".tags.json"
    image_w, image_h = _png_size(png)
    data = _load_json(data_path) if os.path.isfile(data_path) else None
    ranges = _load_json(tags_path) if os.path.isfile(tags_path) else None
    if data is not None:
        size_meta = (data.get("meta") or {}).get("size")
        if isinstance(size_meta, dict) and (size_meta.get("w"), size_meta.get("h")) != (image_w, image_h):
            raise SpriteSheetError(f"the Aseprite JSON describes a {size_meta.get('w')}x{size_meta.get('h')} sheet; "
                                   f"{os.path.basename(png)} is {image_w}x{image_h} (export them together)")
        frames, size = _aseprite_frames(data, image_w, image_h)
    elif ranges is not None:
        frames, size = _grid_frames(ranges, image_w, image_h)
    else:
        frames, size = None, None
    export_tags = ((data or {}).get("meta") or {}).get("frameTags") or []
    if export_tags and ranges is not None and ranges.get("frameTags"):
        raise SpriteSheetError(f"tags are in both {os.path.basename(data_path)} and {os.path.basename(tags_path)}; "
                               "keep one")
    if data is not None and ranges is not None and ("frame_size" in ranges or "duration_ms" in ranges):
        raise SpriteSheetError(f"{os.path.basename(tags_path)}: frame_size and duration_ms are only for a PNG "
                               "without an Aseprite JSON; the JSON already gives them")
    tags, tags_source = (export_tags, "aseprite") if export_tags else \
        ((ranges or {}).get("frameTags") or [], "owner_ranges" if ranges else None)
    out = {"contract": CONTRACT, "image": {"path": os.path.abspath(png), "sha256": _sha256(png), "size": [image_w, image_h]},
           "data": {"path": os.path.abspath(data_path), "sha256": _sha256(data_path)} if data is not None else None,
           "ranges": {"path": os.path.abspath(tags_path), "sha256": _sha256(tags_path)} if ranges is not None else None}
    if frames is None:
        return {**out, "frame_size": None, "frames": [], "animations": [], "anchor_px": None, "anchor_source": None,
                "tags_source": None, "needs_tags": True,
                "missing": f"no Aseprite JSON ({os.path.basename(data_path)}) and no ranges file "
                           f"({os.path.basename(tags_path)}): frame size, durations and animation ranges are unknown"}
    animations = _animations(tags, len(frames)) if tags else []
    anchor, anchor_source = _anchor(data, size)
    return {**out, "frame_size": list(size), "frames": frames, "animations": animations, "anchor_px": anchor,
            "anchor_source": anchor_source, "tags_source": tags_source if animations else None,
            "needs_tags": not animations,
            **({"missing": "no animation tags: tag the ranges in Aseprite and export with --list-tags, or write "
                           f"{os.path.basename(tags_path)}"} if not animations else {})}


def summary(desc: dict) -> str:
    lines = [f"{os.path.basename(desc['image']['path'])}: {desc['image']['size'][0]}x{desc['image']['size'][1]} px"]
    if desc["frame_size"] is None:
        return "\n".join(lines + [f"NEEDS: {desc['missing']}"])
    lines.append(f"{len(desc['frames'])} frames of {desc['frame_size'][0]}x{desc['frame_size'][1]} px; ground anchor "
                 f"{desc['anchor_px']} ({desc['anchor_source']})")
    for a in desc["animations"]:
        ms = sum(desc["frames"][i]["duration_ms"] for i in a["frames"])
        lines.append(f"  {a['name']}: frames {a['from']}-{a['to']} {a['direction']}, {len(a['frames'])} steps, "
                     f"{ms} ms, {'loops' if a['loop'] else 'plays once'}")
    if desc["needs_tags"]:
        lines.append(f"NEEDS: {desc['missing']}")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    args = [a for a in argv if a != "--json"]
    if len(args) != 1:
        print(__doc__.strip().splitlines()[-1].strip(), file=sys.stderr)
        return 2
    try:
        desc = read(args[0])
    except (OSError, SpriteSheetError) as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(desc, indent=1) if "--json" in argv else summary(desc))
    return 3 if desc["needs_tags"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
