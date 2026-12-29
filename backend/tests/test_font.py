from io import BytesIO

import numpy as np
import pytest
import uharfbuzz as hb
from fontTools.ttLib import TTFont

from handfont.font import NoLetters, build_font


class Typed:
    """A text set in a font by the same engine browsers use."""

    def __init__(self, data: bytes) -> None:
        self.font = hb.Font(hb.Face(data))
        self.names = TTFont(BytesIO(data)).getGlyphOrder()

    def __call__(self, text: str) -> tuple[list[str], list[int]]:
        buffer = hb.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        hb.shape(self.font, buffer)
        names = [self.names[info.codepoint] for info in buffer.glyph_infos]
        return names, [position.x_advance for position in buffer.glyph_positions]


@pytest.fixture(scope="session")
def glyphs(readings):
    return [glyph for reading in readings for glyph in reading.glyphs]


@pytest.fixture(scope="session")
def data(glyphs) -> bytes:
    return build_font("Анна's hand", glyphs)


@pytest.fixture(scope="session")
def typed(data) -> Typed:
    return Typed(data)


def test_a_complete_font(data, glyphs):
    font = TTFont(BytesIO(data))
    characters = font.getBestCmap()
    assert all(ord(glyph.box.char) in characters for glyph in glyphs)
    assert {0x20, 0xA0, 0x2019, 0x201C, 0x2014} <= set(characters)
    assert font["name"].getDebugName(1) == "Анна's hand"
    assert font["name"].getDebugName(6) == "shand-Regular"
    assert font["OS/2"].fsType == 0
    # Windows cuts off everything outside of these limits.
    assert font["OS/2"].usWinAscent >= font["head"].yMax
    assert font["OS/2"].usWinDescent >= -font["head"].yMin


def test_outer_shapes_go_clockwise(data):
    points, ends, _ = TTFont(BytesIO(data))["glyf"]["uni006F"].getCoordinates(None)
    x, y = np.array(points)[: ends[0] + 1].T
    outer = np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))
    x, y = np.array(points)[ends[0] + 1 :].T
    inner = np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))
    if abs(outer) < abs(inner):
        outer, inner = inner, outer
    assert outer < 0 < inner


@pytest.mark.parametrize(
    ("text", "swapped"),
    [
        ("oo", [False, True]),
        ("ooo", [False, True, False]),
        ("eve", [False, False, True]),
        ("баобаб", [False, False, False, True, True, False]),
        ("AA", [False, False]),
        ("a long a", [False] * 7 + [False]),
    ],
)
def test_repeated_letters_take_turns(typed, text, swapped):
    names, _ = typed(text)
    assert [name.endswith(".alt") for name in names] == swapped


def test_kerning(typed):
    def width(text: str) -> int:
        return sum(typed(text)[1])

    assert width("To") < width("T") + width("o") - 30
    assert abs(width("no") - width("n") - width("o")) < 30


def test_gap(glyphs, typed):
    wide = Typed(build_font("Wide", glyphs, extra_gap=50))
    assert sum(wide("hello")[1]) == pytest.approx(sum(typed("hello")[1]) + 5 * 50, abs=5)


def test_one_letter_is_enough(glyphs):
    names, _ = Typed(build_font("Dot", [glyph for glyph in glyphs if glyph.box.char == "."]))(".. .")
    assert names == ["uni002E", "uni002E", "space", "uni002E"]


def test_second_version_alone(glyphs):
    only = [glyph for glyph in glyphs if glyph.box.char == "a" and glyph.box.version == 1]
    assert Typed(build_font("A", only))("aa")[0] == ["uni0061", "uni0061"]


def test_no_letters():
    with pytest.raises(NoLetters):
        build_font("Nothing", [])
