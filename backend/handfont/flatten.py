"""Finds a sheet in a photo and makes it flat again."""

import cv2
import numpy as np

from .layout import CELL, COLUMNS, GRID, MARKER, MARKERS, PAGE, ROWS, SHEETS
from .picture import BadPicture
from .sheet import MARKER_SET

# Pixels in a millimetre of the flat sheet.
DOTS = 12
ROUGH_DOTS = 8
# How far from its place a crossing of the printed grid is searched for, in millimetres.
REACH = 2.5


def flatten(photo: np.ndarray) -> tuple[int, np.ndarray]:
    """Which sheet it is, and how dark every spot of it is compared to the bare paper, from 0 to 1."""
    number, to_photo = _find_sheet(photo)
    rough = darkness(_look_up(photo, to_photo, ROUGH_DOTS, None), ROUGH_DOTS)
    return number, darkness(_look_up(photo, to_photo, DOTS, _measure_bend(rough)), DOTS)


def darkness(pixels: np.ndarray, dots: int) -> np.ndarray:
    small = cv2.resize(pixels, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)
    # Closing removes everything dark and thinner than 4 mm, which leaves the paper alone.
    side = dots | 1
    paper = cv2.morphologyEx(small, cv2.MORPH_CLOSE, np.ones((side, side), np.uint8))
    paper = cv2.GaussianBlur(paper, (0, 0), side / 4).astype(np.float32) + 1
    paper = cv2.resize(paper, pixels.shape[1::-1], interpolation=cv2.INTER_LINEAR)
    return np.clip(1 - (pixels.astype(np.float32) + 1) / paper, 0, 1).max(axis=2)


def _find_sheet(photo: np.ndarray) -> tuple[int, np.ndarray]:
    options = cv2.aruco.DetectorParameters()
    options.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    detector = cv2.aruco.ArucoDetector(MARKER_SET, options)
    corners, ids, _ = detector.detectMarkers(cv2.cvtColor(photo, cv2.COLOR_RGB2GRAY))
    seen = {} if ids is None else dict(zip(ids.ravel().tolist(), corners, strict=True))
    seen = {marker: place for marker, place in seen.items() if marker < len(SHEETS) * len(MARKERS)}
    numbers = {marker // len(MARKERS) for marker in seen}
    if len(numbers) > 1:
        raise BadPicture("There are two different sheets in this photo. Take one photo of each.")
    if not seen:
        raise BadPicture(
            "No sheet found. The photo has to show a printed sheet with its black corner squares."
        )
    if len(seen) < 3:
        raise BadPicture(
            f"Only {len(seen)} of the 4 black corner squares can be seen. Take the photo with all four in it."
        )
    square = np.array([(0, 0), (MARKER, 0), (MARKER, MARKER), (0, MARKER)])
    printed = np.concatenate([MARKERS[marker % len(MARKERS)] + square for marker in seen])
    to_photo, _ = cv2.findHomography(printed, np.concatenate([place[0] for place in seen.values()]))
    return numbers.pop(), to_photo


def _look_up(photo: np.ndarray, to_photo: np.ndarray, dots: int, bend: np.ndarray | None) -> np.ndarray:
    """The sheet as if it was scanned, with the given number of pixels in a millimetre."""
    # The way from the sheet to the photo is smooth, so it is worked out once in a few pixels.
    coarse = 8
    width, height = round(PAGE[0] * dots), round(PAGE[1] * dots)
    y, x = np.mgrid[0 : height // coarse + 2, 0 : width // coarse + 2] * coarse / dots
    if bend is not None:
        terms = _terms(x, y)
        x, y = x + terms @ bend[:, 0], y + terms @ bend[:, 1]
    u, v, w = (row[0] * x + row[1] * y + row[2] for row in to_photo)
    places = np.stack([u / w, v / w], axis=2).astype(np.float32)
    shrink = np.array([[1 / coarse, 0, 0], [0, 1 / coarse, 0]])
    flags = cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP
    places = cv2.warpAffine(places, shrink, (width, height), flags=flags)
    return cv2.remap(photo, places, None, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def _measure_bend(flat: np.ndarray) -> np.ndarray | None:
    """Paper is never flat. Its own grid tells how far every part of it has moved.

    The answer is a smooth surface, so a few crossings hidden under letters don't matter.
    """
    arm, reach = round(3 * ROUGH_DOTS), round(REACH * ROUGH_DOTS)
    # Writing is much darker than the grid and would outweigh it.
    pale = np.minimum(flat, 0.3)

    # The quarter below and to the right of a crossing holds a printed letter.
    blank = np.ones_like(pale[: 2 * arm + 1, : 2 * arm + 1])
    blank[arm + ROUGH_DOTS // 2 :, arm + ROUGH_DOTS // 2 :] = 0

    places, moves = [], []
    for row in range(ROWS + 1):
        for column in range(COLUMNS + 1):
            place = GRID[0] + column * CELL, GRID[1] + row * CELL
            x, y = (round(value * ROUGH_DOTS) for value in place)
            margin = arm + reach
            around = pale[y - margin : y + margin + 1, x - margin : x + margin + 1]
            if around.shape != (2 * margin + 1, 2 * margin + 1):
                continue
            match = cv2.matchTemplate(around, _crossing(row, column, arm), cv2.TM_CCOEFF_NORMED, mask=blank)
            _, score, _, (dx, dy) = cv2.minMaxLoc(match)
            if score > 0.45:
                places.append(place)
                moves.append(((dx - reach) / ROUGH_DOTS, (dy - reach) / ROUGH_DOTS))
    if len(places) < 40:
        return None

    terms = _terms(*np.array(places).T)
    moves = np.array(moves)
    trust = np.ones(len(places))
    for _ in range(12):
        bend = np.linalg.lstsq(terms * trust[:, None], moves * trust[:, None], rcond=None)[0]
        # The further a crossing is from the surface, the more likely it was found in a wrong place.
        trust = 1 / (1 + (np.hypot(*(terms @ bend - moves).T) / 0.2) ** 2)
    return bend


def _crossing(row: int, column: int, arm: int) -> np.ndarray:
    """What the grid looks like there. On its border a line ends instead of going through."""
    ruler = np.arange(-arm, arm + 1) / ROUGH_DOTS
    line = np.exp(-((ruler / 0.18) ** 2)).astype(np.float32)
    down = line * np.where(ruler < 0, row > 0, row < ROWS)[:, None]
    across = line[:, None] * np.where(ruler < 0, column > 0, column < COLUMNS)
    return np.maximum(down, across).astype(np.float32)


def _terms(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """All the products of x and y up to the fourth power."""
    x, y = 2 * x / PAGE[0] - 1, 2 * y / PAGE[1] - 1
    return np.stack([x**i * y**j for i in range(5) for j in range(5 - i)], axis=-1)
