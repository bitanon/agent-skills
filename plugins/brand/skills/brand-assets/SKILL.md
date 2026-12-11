---
name: "brand-assets"
description: "Draw, change or check Bitanon brand images: app icons, platform icons, store graphics, banners, logos and lockups. Use when asked to change the icon, logo, brand colors or tagline, to add a banner or store image, to start a product's brand kit, or to regenerate one."
---

# Brand assets: the Bitanon kit, drawn in code

Every Bitanon product draws its brand images with the scripts beside this
file. A project holds only `brand/brand.json`, the images built from it and
`brand/README.md`. First read the repository's notes (last section): they
say where the app draws the mark itself and how its images are installed.
Never edit a PNG or `brand/source/*.svg` by hand: change the scripts or
`brand.json`, then rebuild.

## The identity

- **The b.** A 1 (the stem, with its flag) fused to a 0 (the ring): bits,
  and the first letter of Bitanon. It is `bit_b` in `scripts/shapes.py`.
- **The seal** is the app icon: a guilloche bezel with a gap for the amber
  index, the code ring (24 segments, each filling 62% of its step), the
  face, and the b on an amber disc. At 32 px and below the disc and b stand
  alone (`icon-small`).
- **Guilloche.** Fine woven linework, as on banknotes and passports. New
  pieces carry the b, the seal or guilloche; plain locks and rings read as
  generic.
- **Banners** keep the engraving faint (opacity 0.11, fading toward the
  edges) and clear it behind the words, so the words read first.
- **Type** is Geist, turned into paths by `scripts/glyphs.py`, so the SVGs
  need no font. The lockups set the name in SemiBold over the product line
  in capitals tracked 18%. The banners set the name in Medium, the product
  line in SemiBold amber capitals tracked 22% and the tagline in Regular at
  60% ink (`banner_type` in `scripts/kit.py`).

| Color          | Hex       | Use                            |
| -------------- | --------- | ------------------------------ |
| Ground         | `#0A0B0E` | Backgrounds                    |
| Surface        | `#15171D` | The seal's face                |
| Amber          | `#F59E0B` | The mark, rings and engraving  |
| Amber light    | `#F8B648` | Top of the amber gradient      |
| Ink            | `#F4F4F2` | Text on dark                   |
| Ink on light   | `#16181D` | Text on light                  |
| Amber on light | `#A15C07` | The product line on light      |

## Start a product's kit

Create `brand/brand.json`, build, then write `brand/README.md`: the product,
the files and the build command.

```json
{
  "product": "Authenticator",
  "tagline": "One sentence, in the product's own words.",
  "fonts": "../assets/fonts",
  "outputs": ["logo", "stores", "banners", "flutter"]
}
```

- `product`: one word in title case. The kit writes "Bitanon" before it.
- `fonts`: the folder with `Geist-Regular.ttf`, `Geist-Medium.ttf` and
  `Geist-SemiBold.ttf`, relative to `brand/`. Geist is under the SIL Open
  Font License: keep its license beside the fonts.
- `outputs`: the groups to build.
- `screenshots`: only with the `screenshots` output, described below.

Each output group writes:

- `logo`: `logo/` with the icon, the small icon, the seal, the b in amber,
  black and white, and the lockup for dark and light grounds.
- `stores`: `play-store/icon-512.png`, the Play feature graphic
  `play-store/feature-graphic-1024x500.png` and `app-store/icon-1024.png`.
- `banners`: `banners/` with Open Graph 1200 by 630, GitHub social 1280 by
  640, README 1280 by 320 and X header 1500 by 500.
- `flutter`: `platforms/` with the Android adaptive and legacy icons, the
  iOS and macOS icon sets, the web icons and the Windows `.ico`, at their
  paths in a Flutter app.
- `screenshots`: store screenshots, each capture of the app in a device
  frame under a caption, numbered in order in its set's folder.

## Store screenshots

The product captures its own screens; the kit frames them. Capture the real
app, never a mockup, with sample data and no personal details. The
repository's notes say how its captures are made.

```json
"screenshots": {
  "captures": "captures",
  "sets": [
    {
      "folder": "play-store/screenshots/phone",
      "size": [2160, 3840],
      "screen": 412,
      "corner": 34,
      "shots": [["accounts", "Your codes, sealed\nunder one passphrase"]]
    }
  ]
}
```

- `captures`: the folder of PNG captures, relative to `brand/`.
- Each set: its output `folder`, the canvas `size`, the captures' width in
  logical pixels (`screen`), the screen's corner radius in those pixels
  (`corner`, 16 when left out) and its `shots`: a capture's file name and
  its caption, with `\n` where the line breaks. Sets may share a folder.
- Captions are short claims in the product's words, at most two lines.
- Building them takes a few minutes: `--only screenshots` skips the rest.

Each canvas must be the store's exact shape. Google Play takes PNG or JPEG
up to 8 MB (15 MB for Android XR):

| Slot           | Count   | Shape                              | Sides           |
| -------------- | ------- | ---------------------------------- | --------------- |
| Phone          | 2 to 8  | 9:16 or 16:9                       | 320 to 3840 px  |
| 7-inch tablet  | up to 8 | 9:16 or 16:9                       | 320 to 3840 px  |
| 10-inch tablet | up to 8 | 9:16 or 16:9                       | 1080 to 7680 px |
| Chromebook     | 4 to 8  | 9:16 or 16:9                       | 1080 to 7680 px |
| Android XR     | 4 to 8  | 9:16 or 16:9                       | 720 to 7680 px  |
| Foldable       | 3 to 8  | 1:1 and 4:3 unfolded, 10:16 folded | 960 to 3840 px  |

A 2160 px short side suits every slot: the frame's sizes are drawn for it
and scale with other canvases. Phone captures are taller than 9:16, so they
always go in a frame.

## Build

From the repository root:

```sh
python <this skill's folder>/scripts/build.py brand
```

It needs Python 3.10 or later, Pillow, and Microsoft Edge or Google Chrome,
which renders the SVGs (`BRAND_BROWSER` names another Chromium browser). It
rewrites `brand/source/` and every image. With `--out DIR` it writes the kit
to `DIR` instead, to compare a change with the current kit.

## Change the kit

- Shapes are in `scripts/shapes.py`, each master's layout in
  `scripts/kit.py`, and sizes, paths and output groups in
  `scripts/build.py`.
- A change here reaches every product. Rebuild each product that uses the
  kit, or list the ones still to rebuild.
- For a new asset, add a function to `kit.py` that returns
  `(svg, width, height)`, and add it to `all_masters` there as a function
  of no arguments. In `build.py`, add its name to a group's list in
  `OUTPUTS` and a `save(...)` call for it to that group's `export_`
  function, which writes the images. For a banner, add
  `(name, (width, height))` to `BANNERS` instead: `OUTPUTS` and
  `export_banners` read it. Then list it under "Each output group
  writes" above and in each product's `brand/README.md`.
- A change that should not alter the images, such as a refactor, must
  leave every SVG master byte for byte the same: build to `--out` and
  compare.

## Check

1. Look at the results before showing them. Put the PNGs on one HTML
   contact sheet in a temporary folder, screenshot it with a headless
   browser and read it. Check the icon at 1024, 180, 60, 32 and 16 px; the
   Android foreground inside its 66 dp safe circle; the themed (monochrome)
   icon; the maskable icon inside its 80% circle; banner text against
   the engraving; and each screenshot's shape, size and caption, with no
   code about to change and nothing clipped by the frame's corners.
2. Headless Edge and Chrome can return before writing the screenshot, so
   wait for the file. They can also capture before they finish drawing,
   which leaves a black block: rebuild if one appears. Use a fresh
   `--user-data-dir` for each run, and `--default-background-color=00000000`
   for transparency.
3. Store rules: App Store and iOS icons have no alpha channel, the Play
   feature graphic is 1024 by 500 with no alpha, and the Play icon is
   512 px.
4. Show the owner the rendered result and get a go-ahead before installing
   it.

## Install

- The `flutter` output mirrors the app's folders: from the repository
  root, copy `brand/platforms/` over the root (`cp -r brand/platforms/. .`).
- If the b or the seal changed, update the code that draws them in the app
  (the notes say where) in the same change.

## In this repository

Read `.claude/brand-assets-notes.md` at the repository root when it exists:
where the app draws the mark itself, how it installs its images, its
wording rules and its store screenshots. Where it and this file disagree,
the repository's notes win.
