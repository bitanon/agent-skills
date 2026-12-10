"""Turns text into SVG path data from a TrueType font, with no dependencies.

Reads cmap (format 4), hmtx, loca and glyf, simple and composite glyphs.
Kerning is not applied.
"""

import struct


class Font:
    def __init__(self, path):
        self.data = data = open(path, "rb").read()
        self.tables = {}
        for i in range(struct.unpack(">H", data[4:6])[0]):
            entry = 12 + 16 * i
            tag = data[entry : entry + 4].decode("latin-1")
            self.tables[tag] = struct.unpack(">I", data[entry + 8 : entry + 12])[0]
        head = self.tables["head"]
        self.units = self._u16(head + 18)
        self.long_loca = self._i16(head + 50) == 1
        self.glyph_count = self._u16(self.tables["maxp"] + 4)
        self.metric_count = self._u16(self.tables["hhea"] + 34)
        self._cmap_table = self._find_cmap()

    def _u16(self, at):
        return struct.unpack(">H", self.data[at : at + 2])[0]

    def _i16(self, at):
        return struct.unpack(">h", self.data[at : at + 2])[0]

    def _find_cmap(self):
        base = self.tables["cmap"]
        for i in range(self._u16(base + 2)):
            platform, encoding = self._u16(base + 4 + 8 * i), self._u16(base + 6 + 8 * i)
            offset = struct.unpack(">I", self.data[base + 8 + 8 * i : base + 12 + 8 * i])[0]
            if (platform, encoding) == (3, 1) and self._u16(base + offset) == 4:
                return base + offset
        raise ValueError("no format 4 cmap")

    def glyph_id(self, char):
        sub, code = self._cmap_table, ord(char)
        count = self._u16(sub + 6) // 2
        ends, starts = sub + 14, sub + 16 + 2 * count
        deltas, ranges = starts + 2 * count, starts + 4 * count
        for i in range(count):
            if self._u16(ends + 2 * i) < code:
                continue
            start = self._u16(starts + 2 * i)
            if start > code:
                return 0
            delta, range_offset = self._i16(deltas + 2 * i), self._u16(ranges + 2 * i)
            if range_offset == 0:
                return (code + delta) & 0xFFFF
            glyph = self._u16(ranges + 2 * i + range_offset + 2 * (code - start))
            return (glyph + delta) & 0xFFFF if glyph else 0
        return 0

    def advance(self, glyph):
        index = min(glyph, self.metric_count - 1)
        return self._u16(self.tables["hmtx"] + 4 * index)

    def _glyph_offset(self, glyph):
        loca = self.tables["loca"]
        if self.long_loca:
            at = loca + 4 * glyph
            start, end = struct.unpack(">II", self.data[at : at + 8])
        else:
            start, end = self._u16(loca + 2 * glyph) * 2, self._u16(loca + 2 * glyph + 2) * 2
        return (self.tables["glyf"] + start, end - start)

    def contours(self, glyph):
        """Each contour as a list of (x, y, on_curve) in font units, y up."""
        at, length = self._glyph_offset(glyph)
        if length == 0:
            return []
        count = self._i16(at)
        return self._simple(at, count) if count >= 0 else self._composite(at)

    def _simple(self, at, count):
        ends = [self._u16(at + 10 + 2 * i) for i in range(count)]
        total = ends[-1] + 1 if ends else 0
        p = at + 10 + 2 * count
        p += 2 + self._u16(p)
        flags = []
        while len(flags) < total:
            flag = self.data[p]
            p += 1
            flags.append(flag)
            if flag & 8:
                flags.extend([flag] * self.data[p])
                p += 1
        xs, p = self._coords(flags, p, 2, 16)
        ys, p = self._coords(flags, p, 4, 32)
        points = [(x, y, bool(fl & 1)) for x, y, fl in zip(xs, ys, flags)]
        out, start = [], 0
        for end in ends:
            out.append(points[start : end + 1])
            start = end + 1
        return out

    def _coords(self, flags, p, short, same):
        values, value = [], 0
        for flag in flags:
            if flag & short:
                step = self.data[p]
                p += 1
                value += step if flag & same else -step
            elif not flag & same:
                value += self._i16(p)
                p += 2
            values.append(value)
        return values, p

    def _composite(self, at):
        out, p = [], at + 10
        while True:
            flags, glyph = self._u16(p), self._u16(p + 2)
            p += 4
            if flags & 1:
                dx, dy = self._i16(p), self._i16(p + 2)
                p += 4
            else:
                dx, dy = struct.unpack(">bb", self.data[p : p + 2])
                p += 2
            sx = sy = 1.0
            if flags & 8:
                sx = sy = self._i16(p) / 16384
                p += 2
            elif flags & 0x40:
                sx, sy = self._i16(p) / 16384, self._i16(p + 2) / 16384
                p += 4
            elif flags & 0x80:
                sx, sy = self._i16(p) / 16384, self._i16(p + 6) / 16384
                p += 8
            for contour in self.contours(glyph):
                out.append([(x * sx + dx, y * sy + dy, on) for x, y, on in contour])
            if not flags & 0x20:
                return out


def _contour_path(points, tx):
    """One closed contour as quadratic path data."""
    if not any(on for _, _, on in points):
        return ""
    while not points[0][2]:
        points = points[1:] + points[:1]
    d = [f"M{tx(points[0])}"]
    pending = None
    for point in points[1:] + points[:1]:
        if point[2]:
            d.append(f"Q{tx(pending)} {tx(point)}" if pending else f"L{tx(point)}")
            pending = None
        elif pending:
            mid = ((pending[0] + point[0]) / 2, (pending[1] + point[1]) / 2, True)
            d.append(f"Q{tx(pending)} {tx(mid)}")
            pending = point
        else:
            pending = point
    return "".join(d) + "Z"


def text_path(font, text, size, x, baseline, tracking=0.0):
    """Path data for [text] at [size] px, and the width it takes."""
    scale = size / font.units
    d, pen = [], x
    for char in text:
        glyph = font.glyph_id(char)

        def tx(pt, left=pen):
            return f"{left + pt[0] * scale:.1f} {baseline - pt[1] * scale:.1f}"

        for contour in font.contours(glyph):
            d.append(_contour_path(contour, tx))
        pen += font.advance(glyph) * scale + tracking
    return "".join(d), pen - tracking - x


def ink_top_left(font, text, size):
    """How far the ink of [text] rises above the baseline, and how far its
    first glyph's ink starts right of the pen, in px."""
    scale = size / font.units
    tops = [p[1] for c in text for contour in font.contours(font.glyph_id(c)) for p in contour]
    lefts = [p[0] for contour in font.contours(font.glyph_id(text[0])) for p in contour]
    return max(tops) * scale, min(lefts) * scale


def text_width(font, text, size, tracking=0.0):
    scale = size / font.units
    return sum(font.advance(font.glyph_id(c)) * scale + tracking for c in text) - tracking
