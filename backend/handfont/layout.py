"""Where everything is on the printed sheets. All sizes are in millimetres from the top left corner."""

import string
from dataclasses import dataclass

PAGE = (210.0, 297.0)
COLUMNS, ROWS = 10, 13
CELL = 19.0
GRID = (10.0, 27.0)

# Inside a box, from its top.
BASELINE = 14.0
X_HEIGHT = 5.0
CAP_HEIGHT = 8.0
# The corner of a box where its letter is printed. Nothing is read from there.
LABEL = (4.6, 3.8)

MARKER = 11.0
# Top left, top right, bottom left, bottom right.
MARKERS = ((10.0, 9.0), (189.0, 9.0), (10.0, 278.0), (189.0, 278.0))

LATIN = string.ascii_lowercase
RUSSIAN = "абвгдеёжзийклмнопрстуфхцчшщъыьэюя"
KAZAKH = "әғқңөұүһі"
# Everything that has two boxes, because it often repeats within a word.
TWICE = LATIN + RUSSIAN + KAZAKH + string.digits


@dataclass(frozen=True)
class Box:
    char: str
    version: int


@dataclass(frozen=True)
class Sheet:
    title: str
    boxes: tuple[Box, ...]


def _boxes(chars: str) -> tuple[Box, ...]:
    return tuple(Box(char, version) for char in chars for version in range(2 if char in TWICE else 1))


SHEETS = (
    Sheet(
        "Latin letters, digits and signs",
        _boxes(LATIN + LATIN.upper() + string.digits + string.punctuation),
    ),
    Sheet(
        "Russian and Kazakh letters",
        _boxes(RUSSIAN + KAZAKH + (RUSSIAN + KAZAKH).upper() + "₸№«»"),
    ),
)


def box_corner(index: int) -> tuple[float, float]:
    return GRID[0] + index % COLUMNS * CELL, GRID[1] + index // COLUMNS * CELL
