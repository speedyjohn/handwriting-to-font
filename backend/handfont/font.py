"""Builds a TrueType font out of the letters."""

import re
from datetime import UTC, datetime
from io import BytesIO

import numpy as np
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.otlLib.builder import buildPairPosClassesSubtable, buildValue
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

from .layout import CAP_HEIGHT, KAZAKH, LATIN, RUSSIAN, X_HEIGHT
from .outline import Outline
from .reader import UNITS, Glyph
from .spacing import sample, space

EM = 1000
ASCENT, DESCENT = 900, -320
# Kerning weaker than this can't be seen.
FAINT = 8
# A letter takes its other version if the same one is among this many letters before it.
MEMORY = 4
# Programs put these signs in on their own, nobody writes them by hand.
TWINS = {"'": "\u2018\u2019", '"': "\u201c\u201d\u201e", "-": "\u2010\u2011\u2013\u2014\u2212", " ": "\u00a0"}


class NoLetters(ValueError):
    """There is nothing to make a font of."""


def build_font(name: str, glyphs: list[Glyph], extra_gap: float = 0) -> bytes:
    versions = _sort_versions(glyphs)
    if not versions:
        raise NoLetters("There are no letters in this font yet.")
    names = [name for char in versions for name in _names(char, len(versions[char]))]
    letters = [letter for char in versions for letter in versions[char]]
    chars = [char for char in versions for _ in versions[char]]
    usual = np.array([char in LATIN + RUSSIAN + KAZAKH for char in chars])
    spacing = space(letters, usual)

    shapes, metrics = {".notdef": _empty_box(), "space": TTGlyphPen(None).glyph()}, {".notdef": (560, 60)}
    points = [sample(letter) for letter in letters]
    margins = zip(spacing.left + extra_gap / 2, spacing.right + extra_gap / 2, strict=True)
    advances = []
    for glyph_name, letter, place, (left, right) in zip(names, letters, points, margins, strict=True):
        start, end = place[:, 0].min(), place[:, 0].max()
        shapes[glyph_name] = _draw(letter, left - start)
        advances.append(max(round(end - start + left + right), 20))
        metrics[glyph_name] = (advances[-1], shapes[glyph_name].xMin)
    common = np.array(advances)[usual] if usual.any() else np.array(advances)
    metrics["space"] = (round(0.7 * common.mean() + extra_gap / 2), 0)

    top = max(ASCENT, round(max(place[:, 1].max() for place in points)) + 10)
    bottom = min(DESCENT, round(min(place[:, 1].min() for place in points)) - 10)
    builder = FontBuilder(EM, isTTF=True)
    builder.setupGlyphOrder(list(shapes))
    builder.setupCharacterMap(_character_map(versions))
    builder.setupGlyf(shapes)
    builder.setupHorizontalMetrics(metrics)
    builder.setupHorizontalHeader(ascent=top, descent=bottom)
    builder.setupNameTable(_name_table(name))
    builder.setupOS2(
        version=4,
        sTypoAscender=top,
        sTypoDescender=bottom,
        sTypoLineGap=0,
        usWinAscent=top,
        usWinDescent=-bottom,
        sxHeight=round(X_HEIGHT * UNITS),
        sCapHeight=round(CAP_HEIGHT * UNITS),
        fsType=0,
        fsSelection=1 << 6 | 1 << 7,
        achVendID="HAND",
    )
    builder.setupPost()
    font = builder.font
    font["OS/2"].recalcAvgCharWidth(font)
    font["OS/2"].recalcUnicodeRanges(font)
    font["OS/2"].recalcCodePageRanges(font)
    addOpenTypeFeaturesFromString(font, _taking_turns(versions), tables=["GSUB"])
    _add_kerning(font, versions, spacing.kerning)
    output = BytesIO()
    builder.save(output)
    return output.getvalue()


def _sort_versions(glyphs: list[Glyph]) -> dict[str, list[list[Outline]]]:
    versions: dict[str, list[list[Outline]]] = {}
    boxes = {glyph.box: glyph.outlines for glyph in glyphs}
    for box in sorted(boxes, key=lambda box: (box.char, box.version)):
        versions.setdefault(box.char, []).append(boxes[box])
    return versions


def _names(char: str, count: int) -> list[str]:
    return [f"uni{ord(char):04X}{suffix}" for suffix in ("", ".alt")[:count]]


def _draw(letter: list[Outline], shift: float) -> object:
    glyph = TTGlyphPen(None)
    pen = Cu2QuPen(glyph, max_err=1)
    # TrueType wants outer shapes to go clockwise. The largest one is always an outer shape.
    largest = max((_area(outline[::3]) for outline in letter), key=abs)
    for outline in letter:
        points = outline + np.array([shift, 0])
        if largest > 0:
            points = np.roll(points[::-1], 1, axis=0)
        rows = [tuple(map(float, point)) for point in (*points, points[0])]
        pen.moveTo(rows[0])
        for index in range(1, len(rows), 3):
            pen.curveTo(*rows[index : index + 3])
        pen.closePath()
    shape = glyph.glyph()
    shape.recalcBounds(None)
    return shape


def _area(points: np.ndarray) -> float:
    x, y = points.T
    return float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def _empty_box() -> object:
    pen = TTGlyphPen(None)
    for corners in (
        ((60, 0), (60, 700), (500, 700), (500, 0)),
        ((110, 50), (450, 50), (450, 650), (110, 650)),
    ):
        pen.moveTo(corners[0])
        for corner in corners[1:]:
            pen.lineTo(corner)
        pen.closePath()
    return pen.glyph()


def _character_map(versions: dict[str, list[list[Outline]]]) -> dict[int, str]:
    characters = {ord(" "): "space"} | {ord(char): _names(char, 1)[0] for char in versions}
    for char, twins in TWINS.items():
        if ord(char) in characters:
            characters |= {ord(twin): characters[ord(char)] for twin in twins}
    return characters


def _name_table(name: str) -> dict[str, str]:
    plain = re.sub(r"[^A-Za-z0-9]", "", name) or "Handwriting"
    return {
        "familyName": name,
        "styleName": "Regular",
        "uniqueFontIdentifier": f"{plain}-{datetime.now(UTC):%Y%m%d%H%M%S}",
        "fullName": name,
        "version": "Version 1.000",
        "psName": f"{plain[:50]}-Regular",
    }


def _taking_turns(versions: dict[str, list[list[Outline]]]) -> str:
    """Rules that swap a letter for its other version when it repeats, the nearest one before it decides."""
    pairs = [_names(char, 2) for char in versions if len(versions[char]) == 2]
    if not pairs:
        return ""
    lookups = []
    for first, second in pairs:
        rules = []
        for distance in range(MEMORY):
            between = "@any " * distance
            rules.append(f"ignore sub {second} {between}{first}';")
            rules.append(f"sub {first} {between}{first}' by {second};")
        lookups.append(f"lookup turn_{first} {{ {' '.join(rules)} }} turn_{first};")
    everything = " ".join(name for char in versions for name in _names(char, len(versions[char])))
    return f"@any = [space {everything}];\nfeature calt {{\n{'\n'.join(lookups)}\n}} calt;\n"


def _add_kerning(font: TTFont, versions: dict[str, list[list[Outline]]], kerning: np.ndarray) -> None:
    """Both versions of a letter get the same kerning, which keeps the table small."""
    starts = np.cumsum([0, *(len(letters) for letters in versions.values())])[:-1]
    counts = np.array([len(letters) for letters in versions.values()])
    sums = np.add.reduceat(np.add.reduceat(kerning, starts, axis=0), starts, axis=1)
    values = np.round(sums / np.outer(counts, counts)).astype(int)
    groups = [tuple(_names(char, len(letters))) for char, letters in versions.items()]
    pairs = {
        (groups[first], groups[second]): (buildValue({"XAdvance": int(values[first, second])}), None)
        for first, second in np.argwhere(np.abs(values) >= FAINT)
    }
    if not pairs:
        return
    # The rules for it only make the empty feature, reading so many pairs as text would take seconds.
    addOpenTypeFeaturesFromString(font, "feature kern { pos space space 0; } kern;", tables=["GPOS"])
    lookup = font["GPOS"].table.LookupList.Lookup[0]
    lookup.SubTable = [buildPairPosClassesSubtable(pairs, font.getReverseGlyphMap())]
    lookup.SubTableCount = 1
