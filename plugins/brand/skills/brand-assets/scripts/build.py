"""Builds a project's Bitanon brand kit: the SVG masters in source/, then
every PNG and ICO from them.

    python build.py BRAND_DIR [--out DIR] [--only GROUP ...]

BRAND_DIR holds brand.json:

    {
      "product": "Authenticator",
      "tagline": "One sentence.",
      "fonts": "../assets/fonts",
      "outputs": ["logo", "stores", "banners", "flutter", "screenshots"]
    }

"fonts" is the folder with Geist-Regular, Geist-Medium and Geist-SemiBold
(.ttf), relative to BRAND_DIR. "outputs" picks the groups in OUTPUTS, and
"screenshots", which frames the captures brand.json lists (screenshots.py).
The files go to BRAND_DIR, or to DIR with --out. --only builds just the
groups it names.

Needs Python 3.10 or later, Pillow, and Microsoft Edge or Google Chrome to
render the SVGs. Set BRAND_BROWSER to the path of another Chromium browser.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.dont_write_bytecode = True

from PIL import Image  # noqa: E402

from glyphs import Font  # noqa: E402
from kit import Product, all_masters  # noqa: E402
from screenshots import export_screenshots  # noqa: E402

SCALE = 2
OUT = Path(".")

BROWSERS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
]


def browser():
    for path in [os.environ.get("BRAND_BROWSER", "")] + BROWSERS:
        if path and Path(path).exists():
            return path
    raise SystemExit("No Chromium browser found. Set BRAND_BROWSER to its path.")


def render(svg, width, height):
    """The SVG at SCALE times its size, as RGBA."""
    work = Path(tempfile.mkdtemp(prefix="bitanon-brand-"))
    target = work / "shot.png"
    subprocess.run(
        [
            browser(),
            "--headless=new",
            "--disable-gpu",
            "--hide-scrollbars",
            f"--force-device-scale-factor={SCALE}",
            "--default-background-color=00000000",
            f"--user-data-dir={work / 'profile'}",
            f"--screenshot={target}",
            f"--window-size={width},{height}",
            svg.as_uri(),
        ],
        check=True,
        capture_output=True,
        timeout=120,
    )
    # The launcher can return before its headless process writes the file.
    last, deadline = -1, time.time() + 60
    while time.time() < deadline:
        size = target.stat().st_size if target.exists() else -1
        if size > 0 and size == last:
            break
        last = size
        time.sleep(0.5)
    image = Image.open(target).convert("RGBA")
    image.load()
    shutil.rmtree(work, ignore_errors=True)
    expected = (width * SCALE, height * SCALE)
    return image if image.size == expected else image.resize(expected, Image.LANCZOS)


def save(image, path, size=None, opaque=False):
    out = OUT / path
    out.parent.mkdir(parents=True, exist_ok=True)
    if size:
        image = image.resize((size, size) if isinstance(size, int) else size, Image.LANCZOS)
    if opaque:
        image = image.convert("RGB")
    image.save(out, optimize=True)


IOS = {
    "20x20@1x": 20, "20x20@2x": 40, "20x20@3x": 60,
    "29x29@1x": 29, "29x29@2x": 58, "29x29@3x": 87,
    "40x40@1x": 40, "40x40@2x": 80, "40x40@3x": 120,
    "60x60@2x": 120, "60x60@3x": 180,
    "76x76@1x": 76, "76x76@2x": 152, "83.5x83.5@2x": 167,
    "1024x1024@1x": 1024,
}
ANDROID = {"mdpi": 1, "hdpi": 1.5, "xhdpi": 2, "xxhdpi": 3, "xxxhdpi": 4}

ADAPTIVE_XML = """<?xml version="1.0" encoding="utf-8"?>
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@color/ic_launcher_background"/>
    <foreground android:drawable="@mipmap/ic_launcher_foreground"/>
    <monochrome android:drawable="@mipmap/ic_launcher_monochrome"/>
</adaptive-icon>
"""
BACKGROUND_XML = """<?xml version="1.0" encoding="utf-8"?>
<resources>
    <color name="ic_launcher_background">#101217</color>
</resources>
"""


def export_logo(art):
    save(art["icon"], "logo/icon.png", 1024, opaque=True)
    save(art["icon-small"], "logo/icon-small.png", 512)
    for name in ["seal", "mark-amber", "mark-black", "mark-white"]:
        save(art[name], f"logo/{name}.png", 1024)
    for name in ["lockup-dark", "lockup-light"]:
        save(art[name], f"logo/{name}.png")


def export_stores(art):
    save(art["icon"], "play-store/icon-512.png", 512)
    save(art["feature-graphic"], "play-store/feature-graphic-1024x500.png", (1024, 500), opaque=True)
    save(art["icon"], "app-store/icon-1024.png", 1024, opaque=True)


BANNERS = [
    ("social", (1200, 630)),
    ("github-social", (1280, 640)),
    ("readme-banner", (1280, 320)),
    ("x-header", (1500, 500)),
]


def export_banners(art):
    for name, size in BANNERS:
        save(art[name], f"banners/{name}-{size[0]}x{size[1]}.png", size, opaque=True)


def export_flutter(art):
    """A Flutter app's icons for every platform, at their paths in the app."""
    small, tile, icon = art["icon-small"], art["icon-tile"], art["icon"]
    platforms = "platforms/"
    res = platforms + "android/app/src/main/res/"
    for density, factor in ANDROID.items():
        folder = f"{res}mipmap-{density}/"
        save(tile, folder + "ic_launcher.png", round(48 * factor))
        save(art["android-foreground"], folder + "ic_launcher_foreground.png", round(108 * factor))
        save(art["android-monochrome"], folder + "ic_launcher_monochrome.png", round(108 * factor))
    (OUT / res / "mipmap-anydpi-v26").mkdir(parents=True, exist_ok=True)
    (OUT / res / "mipmap-anydpi-v26/ic_launcher.xml").write_text(ADAPTIVE_XML, encoding="utf-8", newline="\n")
    (OUT / res / "values").mkdir(parents=True, exist_ok=True)
    (OUT / res / "values/ic_launcher_background.xml").write_text(BACKGROUND_XML, encoding="utf-8", newline="\n")

    ios = platforms + "ios/Runner/Assets.xcassets/AppIcon.appiconset/"
    for name, size in IOS.items():
        save(icon, f"{ios}Icon-App-{name}.png", size, opaque=True)

    mac = platforms + "macos/Runner/Assets.xcassets/AppIcon.appiconset/"
    for size in [16, 32]:
        save(small, f"{mac}app_icon_{size}.png", size)
    for size in [64, 128, 256, 512, 1024]:
        save(art["icon-macos"], f"{mac}app_icon_{size}.png", size)

    web = platforms + "web/"
    save(small, web + "favicon.png", 32)
    save(tile, web + "icons/Icon-192.png", 192)
    save(tile, web + "icons/Icon-512.png", 512)
    save(art["icon-maskable"], web + "icons/Icon-maskable-192.png", 192)
    save(art["icon-maskable"], web + "icons/Icon-maskable-512.png", 512)

    ico = OUT / platforms / "windows/runner/resources/app_icon.ico"
    ico.parent.mkdir(parents=True, exist_ok=True)
    frames = [small.resize((s, s), Image.LANCZOS) for s in (16, 24, 32)]
    frames += [tile.resize((s, s), Image.LANCZOS) for s in (48, 64, 128)]
    tile.resize((256, 256), Image.LANCZOS).save(
        ico, format="ICO", sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)], append_images=frames
    )


# Each output group: the masters it needs and how it saves them.
OUTPUTS = {
    "logo": (
        ["icon", "icon-small", "seal", "mark-amber", "mark-black", "mark-white", "lockup-dark", "lockup-light"],
        export_logo,
    ),
    "stores": (["icon", "feature-graphic"], export_stores),
    "banners": ([name for name, _ in BANNERS], export_banners),
    "flutter": (
        ["icon", "icon-small", "icon-tile", "icon-macos", "android-foreground", "android-monochrome", "icon-maskable"],
        export_flutter,
    ),
}


def main():
    global OUT
    parser = argparse.ArgumentParser(description="Build a Bitanon brand kit.")
    parser.add_argument("brand_dir", type=Path, help="the folder that holds brand.json")
    parser.add_argument("--out", type=Path, help="where to write the kit; BRAND_DIR when left out")
    parser.add_argument("--only", nargs="+", metavar="GROUP", help="build only these output groups")
    args = parser.parse_args()
    config = json.loads((args.brand_dir / "brand.json").read_text(encoding="utf-8"))
    product = Product(config["product"], config["tagline"])
    groups = config["outputs"]
    known = [*OUTPUTS, "screenshots"]
    unknown = [g for g in groups + (args.only or []) if g not in known]
    if unknown:
        raise SystemExit(f"Unknown outputs {unknown}; choose from {known}.")
    if args.only:
        groups = [g for g in groups if g in args.only]
    OUT = (args.out or args.brand_dir).resolve()
    fonts_dir = (args.brand_dir / config["fonts"]).resolve()
    fonts = {w: Font(fonts_dir / f"Geist-{w}.ttf") for w in ("Regular", "Medium", "SemiBold")}
    masters = all_masters(fonts, product)
    drawn = [g for g in groups if g in OUTPUTS]
    needed = [name for name in masters if any(name in OUTPUTS[g][0] for g in drawn)]
    source = OUT / "source"
    source.mkdir(parents=True, exist_ok=True)
    art = {}
    for name in needed:
        svg, width, height = masters[name]()
        path = source / f"{name}.svg"
        path.write_text(svg, encoding="utf-8", newline="\n")
        art[name] = render(path, width, height)
        print("rendered", name)
    for group in drawn:
        OUTPUTS[group][1](art)
    if "screenshots" in groups:
        export_screenshots(config, args.brand_dir.resolve(), fonts, render, OUT)
    print("done:", OUT)


if __name__ == "__main__":
    main()
