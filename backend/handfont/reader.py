"""Reads the letters off a photo of a filled in sheet."""

from dataclasses import dataclass

import cv2
import numpy as np

from .flatten import DOTS, flatten
from .layout import BASELINE, CAP_HEIGHT, CELL, COLUMNS, GRID, LABEL, ROWS, SHEETS, Box, box_corner
from .outline import Outline, pen_width, trace
from .picture import BadPicture

# Font units in a millimetre, a capital letter is 700 units tall.
UNITS = 700 / CAP_HEIGHT
# The smallest dot, in square millimetres.
DOT = 0.1
EMPTY = "The boxes on this sheet are empty, or the pen is too pale. Use a dark pen."


@dataclass
class Glyph:
    box: Box
    # In font units, y up from the line the letters stand on.
    outlines: list[Outline]


@dataclass
class Reading:
    sheet: int
    glyphs: list[Glyph]
    # In millimetres.
    pen: float


def read_sheet(photo: np.ndarray) -> Reading:
    number, dark = flatten(photo)
    boxes = SHEETS[number].boxes
    grid = _cut_grid(dark)
    level, ink_level = _find_level(grid)
    owners, pieces = _share_out(grid, level, ink_level)

    glyphs = []
    for index, box in enumerate(boxes):
        own = np.flatnonzero(owners == index)
        if len(own):
            outlines = _read_box(grid, pieces, own, index, level)
            if outlines:
                glyphs.append(Glyph(box, outlines))
    if not glyphs:
        raise BadPicture(EMPTY)
    pen = np.median([pen_width(glyph.outlines) for glyph in glyphs]) / UNITS
    return Reading(number, glyphs, float(pen))


def read_drawing(pixels: np.ndarray) -> list[Outline]:
    """A letter drawn on the screen. The picture is one empty box."""
    side = round(CELL * DOTS)
    dark = 1 - cv2.resize(pixels, (side, side), interpolation=cv2.INTER_AREA).max(axis=2) / 255
    outlines = trace(dark, 0.5, DOTS)
    if not outlines:
        raise BadPicture("There is nothing drawn.")
    return [_to_units(outline, 0) for outline in outlines]


def _cut_grid(dark: np.ndarray) -> np.ndarray:
    """Only the boxes, without the printed letters in their corners."""
    left, top = (round(value * DOTS) for value in GRID)
    grid = dark[top : top + round(ROWS * CELL * DOTS), left : left + round(COLUMNS * CELL * DOTS)].copy()
    width, height = (round(value * DOTS) for value in LABEL)
    for index in range(ROWS * COLUMNS):
        x, y = _box_place(index)
        grid[y : y + height, x : x + width] = 0
    return grid


def _box_place(index: int) -> tuple[int, int]:
    x, y = box_corner(index)
    return round((x - GRID[0]) * DOTS), round((y - GRID[1]) * DOTS)


def _find_level(grid: np.ndarray) -> tuple[float, float]:
    """Everything darker than the first number is ink, the second is how dark ink usually is.

    The places of the printed lines are known, so they show how dark a line can get.
    """
    step = round(CELL * DOTS)
    lines = np.concatenate([grid[step::step].ravel(), grid[:, step::step].ravel()])
    line_level = float(np.median(lines))
    drawn = grid[grid > max(1.35 * line_level, 0.16)]
    if len(drawn) < DOT * DOTS**2:
        raise BadPicture(EMPTY)
    ink_level = float(np.percentile(drawn, 70))
    return max(ink_level / 2, line_level + 0.05), ink_level


def _share_out(grid: np.ndarray, level: float, ink_level: float) -> tuple[np.ndarray, np.ndarray]:
    """Every separate piece of ink goes to the box that holds most of it, so tails may cross the lines."""
    count, pieces, stats, _ = cv2.connectedComponentsWithStats((grid > level).astype(np.uint8))
    y, x = np.nonzero(pieces)
    piece = pieces[y, x]
    side = CELL * DOTS
    index = (y // side).astype(int) * COLUMNS + (x // side).astype(int)
    boxes = ROWS * COLUMNS
    shares = np.bincount(piece * boxes + index, minlength=count * boxes).reshape(count, boxes)
    owners = shares.argmax(axis=1)

    darkest = np.zeros(count)
    np.maximum.at(darkest, piece, grid[y, x])
    dirt = (stats[:, cv2.CC_STAT_AREA] < DOT * DOTS**2) | (darkest < 0.7 * ink_level)
    owners[dirt] = -1
    owners[0] = -1
    if (stats[1:, [cv2.CC_STAT_WIDTH, cv2.CC_STAT_HEIGHT]] > 2.5 * side).any():
        raise BadPicture("The letters run into the printed lines or into each other. Use a darker pen.")
    return owners, pieces


def _read_box(
    grid: np.ndarray, pieces: np.ndarray, own: np.ndarray, index: int, level: float
) -> list[Outline]:
    x, y = _box_place(index)
    side = round(CELL * DOTS)
    margin = side // 2
    top, left = max(y - margin, 0), max(x - margin, 0)
    window = np.s_[top : y + side + margin, left : x + side + margin]
    mine = np.isin(pieces[window], own).astype(np.uint8)
    near = cv2.dilate(mine, np.ones((5, 5), np.uint8))
    shift = np.array([x - left, y - top]) / DOTS
    return [_to_units(outline, shift) for outline in trace(grid[window] * near, level, DOTS)]


def _to_units(outline: Outline, shift: np.ndarray | float) -> Outline:
    x, y = (outline - shift).T
    return np.stack([x, BASELINE - y], axis=1) * UNITS
