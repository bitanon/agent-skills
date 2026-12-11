"""Store screenshots: each capture of the app in a device frame, under a
caption, on the brand's engraved ground.

brand.json lists them under "screenshots" (see SKILL.md). The captures are
the product's own: real screens of the app, saved as PNGs.
"""

import math
import shutil
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from glyphs import ink_top_left, text_path, text_width
from kit import INK, document
from shapes import AMBER, f, guilloche

# Sizes in pixels on a canvas whose short side is BASE; other canvases scale.
BASE = 2160
CAPTION, LEADING, TOP, GAP, BOTTOM, SIDE = 150, 1.18, 230, 170, 150, 160
BEZEL, BEZEL_COLOR, EDGE = 26, (28, 31, 39, 255), (255, 255, 255, 40)


def device_box(size, capture, lines, unit):
    """Where the capture goes, (x, y, width, height): under a caption of
    [lines] lines, as large as fits."""
    width, height = size
    top = round((TOP + lines * CAPTION * LEADING + GAP) * unit)
    box_h = height - top - round(BOTTOM * unit)
    box_w = round(box_h * capture.width / capture.height)
    if box_w > width - 2 * SIDE * unit:
        box_w = round(width - 2 * SIDE * unit)
        box_h = round(box_w * capture.height / capture.width)
    return (width - box_w) // 2, top, box_w, box_h


def frame_svg(fonts, size, caption, box, unit):
    """The ground, the engraving around the device and the caption."""
    width, height = size
    font, px = fonts["SemiBold"], CAPTION * unit
    words = []
    for i, line in enumerate(caption.split("\n")):
        rise, left = ink_top_left(font, line, px)
        w = text_width(font, line, px, -px * 0.01) - left
        d, _ = text_path(font, line, px, (width - w) / 2 - left, TOP * unit + rise + i * px * LEADING, -px * 0.01)
        words.append(f'<path d="{d}" fill="{INK}"/>')
    _, y, w, h = box
    cx, cy = width / 2, y + h / 2
    reach = math.hypot(max(cx, width - cx), max(cy, height - cy))
    bands, r = [], min(w, h) * 0.45
    while r < reach:
        waves = max(12, round(2 * math.pi * r / (116 * unit)))
        bands.append(guilloche(r, 12 * unit, waves, 9, 3 * unit, 0.11, cx, cy, uid=f"band{len(bands)}"))
        r += 144 * unit
    extra = (
        f'<radialGradient id="fade" gradientUnits="userSpaceOnUse" cx="{f(cx)}" cy="{f(cy)}" r="{f(reach)}">'
        '<stop offset="0" stop-color="#fff" stop-opacity="0.9"/>'
        '<stop offset="0.6" stop-color="#fff" stop-opacity="0.35"/>'
        '<stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>'
        f'<mask id="engrave" maskUnits="userSpaceOnUse" x="0" y="0" width="{width}" height="{height}">'
        f'<rect width="{width}" height="{height}" fill="url(#fade)"/></mask>'
        f'<radialGradient id="glow" gradientUnits="userSpaceOnUse" cx="{f(cx)}" cy="{f(cy)}" r="{f(max(w, h))}">'
        f'<stop offset="0" stop-color="{AMBER}" stop-opacity="0.14"/>'
        f'<stop offset="1" stop-color="{AMBER}" stop-opacity="0"/></radialGradient>'
    )
    body = (
        f'<rect width="{width}" height="{height}" fill="url(#ground)"/>'
        f'<g mask="url(#engrave)">{"".join(bands)}</g>'
        f'<rect width="{width}" height="{height}" fill="url(#glow)"/>' + "".join(words)
    )
    return document(width, height, body, caption.replace("\n", " "), extra)


def _rounded(size, radius, scale=4):
    """A mask of a rounded rectangle, smoothed by drawing it larger."""
    big = Image.new("L", (size[0] * scale, size[1] * scale), 0)
    ImageDraw.Draw(big).rounded_rectangle((0, 0, size[0] * scale - 1, size[1] * scale - 1), radius * scale, fill=255)
    return big.resize(size, Image.LANCZOS)


def place(ground, capture, box, radius, unit):
    """Draws [capture] into [box] on [ground]: a bezel, its shadow and the
    screen with corners of [radius]."""
    x0, y0, width, height = box
    bezel = round(BEZEL * unit)
    outer = (width + 2 * bezel, height + 2 * bezel)
    x, y = x0 - bezel, y0 - bezel
    lift = Image.new("L", ground.size, 0)
    lift.paste(_rounded(outer, radius + bezel), (x, y + round(40 * unit)))
    shadow = Image.new("RGBA", ground.size, (0, 0, 0, 0))
    shadow.putalpha(lift.filter(ImageFilter.GaussianBlur(70 * unit)).point(lambda v: v * 0.55))
    ground.alpha_composite(shadow)
    # The edge goes on its own layer so its alpha blends into the bezel.
    edge = Image.new("RGBA", outer, (0, 0, 0, 0))
    ImageDraw.Draw(edge).rounded_rectangle(
        (0, 0, outer[0] - 1, outer[1] - 1), radius + bezel, outline=EDGE, width=round(4 * unit)
    )
    body = Image.new("RGBA", outer, BEZEL_COLOR)
    body.alpha_composite(edge)
    ground.paste(body, (x, y), _rounded(outer, radius + bezel))
    ground.paste(capture.resize((width, height), Image.LANCZOS), (x0, y0), _rounded((width, height), radius))
    return ground


def export_screenshots(config, brand_dir, fonts, render, out):
    """Frames every shot in [config]'s screenshots, numbering them in order
    within each folder. [render] turns an SVG file into an image."""
    shots = config["screenshots"]
    captures = (brand_dir / shots["captures"]).resolve()
    work = Path(tempfile.mkdtemp(prefix="bitanon-shots-"))
    counts = {}
    for group in shots["sets"]:
        size, folder = tuple(group["size"]), group["folder"]
        unit = min(size) / BASE
        for name, caption in group["shots"]:
            capture = Image.open(captures / f"{name}.png").convert("RGBA")
            box = device_box(size, capture, caption.count("\n") + 1, unit)
            radius = round(group.get("corner", 16) * box[2] / group["screen"])
            svg = work / f"{name}.svg"
            svg.write_text(frame_svg(fonts, size, caption, box, unit), encoding="utf-8", newline="\n")
            ground = render(svg, *size).resize(size, Image.LANCZOS)
            counts[folder] = counts.get(folder, 0) + 1
            path = out / folder / f"{counts[folder]:02d}-{name}.png"
            path.parent.mkdir(parents=True, exist_ok=True)
            place(ground, capture, box, radius, unit).convert("RGB").save(path, optimize=True)
            print("framed", path.relative_to(out))
    shutil.rmtree(work, ignore_errors=True)
