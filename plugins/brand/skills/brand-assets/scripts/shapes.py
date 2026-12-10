"""The Bitanon shapes: the bit b, the code ring and guilloche engraving.

Everything is drawn in a 1024 unit square centred on (512, 512).
"""

import math

GROUND = "#0A0B0E"
SURFACE = "#15171D"
AMBER = "#F59E0B"
AMBER_HI = "#F8B648"
C = 512


def f(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


def point(r, angle, cx=C, cy=C):
    return cx + r * math.cos(angle), cy + r * math.sin(angle)


def defs():
    """Gradients every document shares."""
    return f"""<linearGradient id="amber" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="{AMBER_HI}"/><stop offset="1" stop-color="{AMBER}"/>
</linearGradient>
<linearGradient id="ground" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#17191F"/><stop offset="1" stop-color="{GROUND}"/>
</linearGradient>"""


def ticks(count, r0, r1, width, color, cx=C, cy=C):
    d = []
    for i in range(count):
        angle = -math.pi / 2 + i * 2 * math.pi / count
        x0, y0 = point(r0, angle, cx, cy)
        x1, y1 = point(r1, angle, cx, cy)
        d.append(f"M{f(x0)} {f(y0)}L{f(x1)} {f(y1)}")
    return (
        f'<path d="{"".join(d)}" stroke="{color}" stroke-width="{f(width)}" '
        'stroke-linecap="round" fill="none"/>'
    )


def segments(count, r, width, color, fill=0.62):
    """The app's code ring: butt-capped arcs centred on each step."""
    step = 2 * math.pi / count
    d = []
    for i in range(count):
        mid = -math.pi / 2 + i * step
        x0, y0 = point(r, mid - step * fill / 2)
        x1, y1 = point(r, mid + step * fill / 2)
        d.append(f"M{f(x0)} {f(y0)}A{f(r)} {f(r)} 0 0 1 {f(x1)} {f(y1)}")
    return f'<path d="{"".join(d)}" fill="none" stroke="{color}" stroke-width="{f(width)}"/>'


def _ring(rm, amp, waves, phase, wobble, steps, cx, cy):
    pts = []
    for i in range(steps):
        t = 2 * math.pi * i / steps
        r = rm + amp * (math.sin(waves * t + phase) + wobble * math.sin(3 * t - phase))
        pts.append(point(r, t, cx, cy))
    return "M" + "L".join(f"{f(x)} {f(y)}" for x, y in pts) + "Z"


def guilloche(rm, amp, waves, copies, width, opacity, cx=C, cy=C, color=AMBER, uid=None):
    """A woven band of phase-shifted sine rings, as on banknotes.

    With a [uid], the rings have no wobble, so each is the first one turned:
    the band stores one ring and reuses it, which keeps large bands small.
    """
    style = (
        f'fill="none" stroke="{color}" stroke-opacity="{opacity}" '
        f'stroke-width="{f(width)}" stroke-linejoin="round"'
    )
    if uid is None:
        steps = max(256, waves * 16)
        d = "".join(
            _ring(rm, amp, waves, 2 * math.pi * k / copies, 0.25, steps, cx, cy)
            for k in range(copies)
        )
        return f'<path d="{d}" {style}/>'
    ring = _ring(rm, amp, waves, 0, 0, max(256, waves * 12), cx, cy)
    turns = "".join(
        f'<use href="#{uid}" transform="rotate({360 * k / (copies * waves):.4f} {f(cx)} {f(cy)})"/>'
        for k in range(1, copies)
    )
    return f'<g {style}><path id="{uid}" d="{ring}"/>{turns}</g>'


def bit_b(cx, cy, height, fill):
    """The b: a 1, with its flag, fused to a 0. Centred optically on (cx, cy)."""
    stem, radius, ring = height * 0.16, height * 0.35, height * 0.15
    flag = stem * 1.05
    width = flag + stem / 2 + 2 * radius - ring / 2
    x = cx + height * 0.02 - width / 2 + flag
    top = cy - height / 2 - height * 0.015
    bx, by = x + stem / 2 + radius - ring / 2, top + height - radius
    return (
        f'<g fill="{fill}" stroke="{fill}">'
        f'<rect x="{f(x)}" y="{f(top)}" width="{f(stem)}" height="{f(height)}" '
        f'rx="{f(stem / 2)}" stroke-width="0"/>'
        f'<path d="M{f(x + stem / 2)} {f(top + stem / 2)}l{f(-flag)} {f(flag * 0.8)}" '
        f'stroke-width="{f(stem)}" stroke-linecap="round" fill="none"/>'
        f'<circle cx="{f(bx)}" cy="{f(by)}" r="{f(radius - ring / 2)}" '
        f'stroke-width="{f(ring)}" fill="none"/></g>'
    )


# The seal's outer edge, used to size it: the rim's radius plus half its line.
SEAL_RADIUS = 416.5


def seal(uid):
    """The engraved seal: guilloche bezel, index, code ring, face and the b."""
    left, right = point(440, -math.pi / 2 - 0.085), point(440, -math.pi / 2 + 0.085)
    return f"""<mask id="gap-{uid}" maskUnits="userSpaceOnUse" x="0" y="0" width="1024" height="1024">
  <rect width="1024" height="1024" fill="#fff"/>
  <path d="M{C} {C}L{f(left[0])} {f(left[1])}L{f(right[0])} {f(right[1])}Z" fill="#000"/>
</mask>
<g mask="url(#gap-{uid})">
  <circle cx="{C}" cy="{C}" r="414" fill="none" stroke="{AMBER}" stroke-opacity="0.8" stroke-width="5"/>
  {guilloche(375, 17, 24, 14, 2.2, 0.62)}
  <circle cx="{C}" cy="{C}" r="336" fill="none" stroke="{AMBER}" stroke-opacity="0.8" stroke-width="5"/>
</g>
{ticks(1, 345, 405, 20, AMBER)}
{segments(24, 298, 34, AMBER)}
<circle cx="{C}" cy="{C}" r="270" fill="{SURFACE}" stroke="#fff" stroke-opacity="0.14" stroke-width="4"/>
{ticks(12, 224, 244, 6, "rgba(255,255,255,0.16)")}
<circle cx="{C}" cy="{C}" r="178" fill="url(#amber)"/>
{guilloche(160, 6, 20, 8, 1.6, 0.22, color="#B45309")}
{bit_b(C, C, 240, GROUND)}"""


def seal_mono(uid, color="#000"):
    """The seal as one flat color, for themed icons: rims, ring and a cut b."""
    return f"""<mask id="cut-{uid}" maskUnits="userSpaceOnUse" x="0" y="0" width="1024" height="1024">
  <rect width="1024" height="1024" fill="#fff"/>
  {bit_b(C, C, 240, "#000")}
</mask>
<circle cx="{C}" cy="{C}" r="406" fill="none" stroke="{color}" stroke-width="20"/>
{ticks(1, 345, 405, 20, color)}
<circle cx="{C}" cy="{C}" r="352" fill="none" stroke="{color}" stroke-width="8"/>
{segments(24, 298, 34, color)}
<circle cx="{C}" cy="{C}" r="190" fill="{color}" mask="url(#cut-{uid})"/>"""


def place(content, scale, cx=C, cy=C):
    """Draws 1024 unit [content] scaled about its centre, centred on (cx, cy)."""
    return (
        f'<g transform="translate({f(cx)} {f(cy)}) scale({scale:.4f}) '
        f'translate(-{C} -{C})">{content}</g>'
    )
