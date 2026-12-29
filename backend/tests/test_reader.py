import cv2
import numpy as np
import pytest
from conftest import take_photo
from hand import DOTS, Shot, fill_in, way_of_pen, write

from handfont.layout import CAP_HEIGHT, SHEETS
from handfont.picture import BadPicture
from handfont.reader import UNITS, read_drawing, read_sheet
from handfont.spacing import sample

SHOTS = {
    "ballpoint": Shot(ink=(52, 84, 176), pen=0.5),
    "marker": Shot(ink=(24, 24, 26), pen=1.1),
    "black and white printer": Shot(ink=(40, 40, 48), grey=True),
    "dark desk": Shot(desk=(34, 32, 30), shade=0.5),
    "white desk": Shot(desk=(236, 234, 230)),
    "upside down": Shot(corners=((0.95, 0.96), (0.05, 0.95), (0.03, 0.04), (0.97, 0.05))),
    "from the side": Shot(corners=((0.16, 0.1), (0.84, 0.13), (0.97, 0.95), (0.03, 0.93)), bend=2.2),
}


# OpenCV draws soft lines a pixel wider than asked.
PEN = Shot().pen + 1 / DOTS


def check(reading, sheet: int, skip: str = "") -> None:
    """Every letter is there, and it is as tall as it was written."""
    assert reading.sheet == sheet
    expected = [box for box in SHEETS[sheet].boxes if box.char not in skip]
    assert [glyph.box for glyph in reading.glyphs] == expected
    for glyph in reading.glyphs:
        strokes = np.concatenate(way_of_pen(glyph.box.char))
        points = sample(glyph.outlines) / UNITS
        # The hand itself varies a little.
        assert abs(points[:, 1].max() - strokes[:, 1].max() - reading.pen / 2) < 0.9, glyph.box
        assert abs(points[:, 1].min() - strokes[:, 1].min() + reading.pen / 2) < 0.9, glyph.box


@pytest.mark.parametrize("sheet", range(len(SHEETS)))
def test_reads_every_box(readings, sheet):
    check(readings[sheet], sheet)


@pytest.mark.parametrize("name", SHOTS)
def test_pens_and_light(name):
    check(read_sheet(take_photo(1, SHOTS[name])), 1)


def test_letters_stand_on_the_line(readings):
    heights = [
        sample(glyph.outlines)[:, 1]
        for reading in readings
        for glyph in reading.glyphs
        if glyph.box.char in "xкнипт"
    ]
    thickness = PEN * UNITS / 2
    assert np.mean([height.min() for height in heights]) == pytest.approx(-thickness, abs=14)
    assert np.mean([height.max() for height in heights]) == pytest.approx(4.8 * UNITS + thickness, abs=12)


def test_shapes_match_the_ink():
    """The outlines painted over the ink they come from: hardly a pixel differs."""
    shot = Shot()
    flat = fill_in(0, shot, np.random.default_rng(5))
    ink = write(0, shot.pen, np.random.default_rng(5)) > 0.5
    reading = read_sheet(np.clip(flat, 0, 255).astype(np.uint8))
    glyph = next(glyph for glyph in reading.glyphs if glyph.box.char == "B")
    left, top = round((10 + 3 * 19) * DOTS), round((27 + 5 * 19) * DOTS)
    drawn = np.zeros((19 * DOTS, 19 * DOTS), dtype=np.uint8)
    curves = [sample([outline]) / UNITS * (1, -1) + (0, 14) for outline in glyph.outlines]
    cv2.fillPoly(drawn, [np.round(curve * DOTS - 0.5).astype(int) for curve in curves], 1)
    written = ink[top : top + 19 * DOTS, left : left + 19 * DOTS]
    assert (drawn.astype(bool) & written).sum() / (drawn.astype(bool) | written).sum() > 0.85


def test_pen_width(readings):
    assert readings[0].pen == pytest.approx(PEN, abs=0.05)


def test_empty_boxes_are_skipped():
    check(read_sheet(take_photo(0, Shot(), skip="qwerty@#")), 0, skip="qwerty@#")


def test_one_corner_missing():
    photo = take_photo(0, Shot(bend=0.5))
    photo[2550:, 1850:] = 90
    glyphs = read_sheet(photo).glyphs
    assert len(glyphs) > 115


@pytest.mark.parametrize(
    ("spoil", "message"),
    [
        (lambda photo: photo[600:1500, 300:], "No sheet found"),
        (lambda photo: photo[:1500], "Only 2 of the 4"),
        (lambda photo: np.full((400, 300, 3), 255, dtype=np.uint8), "No sheet found"),
    ],
)
def test_not_a_whole_sheet(photos, spoil, message):
    with pytest.raises(BadPicture, match=message):
        read_sheet(spoil(photos[0]))


def test_two_sheets_at_once(photos):
    with pytest.raises(BadPicture, match="two different sheets"):
        read_sheet(np.hstack(photos))


def test_empty_sheet():
    everything = "".join(box.char for box in SHEETS[0].boxes)
    with pytest.raises(BadPicture, match="empty"):
        read_sheet(take_photo(0, Shot(), skip=everything))


def test_drawing():
    canvas = np.full((380, 380, 3), 255, dtype=np.uint8)
    # One millimetre is 20 pixels here: from the line up to the height of a capital letter.
    cv2.line(canvas, (190, 280), (190, 280 - round(CAP_HEIGHT * 20)), (0, 0, 0), 12)
    (outline,) = read_drawing(canvas)
    points = sample([outline])
    assert points[:, 1].max() == pytest.approx(700, abs=35)
    assert np.ptp(points[:, 0]) == pytest.approx(0.6 * UNITS, abs=10)
    with pytest.raises(BadPicture, match="nothing drawn"):
        read_drawing(np.full((50, 50, 3), 255, dtype=np.uint8))
