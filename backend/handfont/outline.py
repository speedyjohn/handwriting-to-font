"""Turns a patch of ink into smooth curves."""

import contourpy
import cv2
import numpy as np

# How far a curve may be from the ink, and how far apart the points it is fitted to are. In millimetres.
TOLERANCE = 0.045
STEP = 0.07
# Shapes and holes smaller than this are dirt, in square millimetres.
SPECK = 0.06
SHARP = np.radians(62)

# A closed outline as x, y rows: a point, its two handles, the next point and so on.
Outline = np.ndarray


def trace(ink: np.ndarray, level: float, dots: float) -> list[Outline]:
    """Outlines in millimetres from the top left corner. Ink is on the right of the way, y points down."""
    padded = cv2.GaussianBlur(np.pad(ink, 3), (0, 0), 0.08 * dots)
    outlines = []
    # Reading the grey edge instead of black and white pixels makes the outline finer than the pixels are.
    for line in contourpy.contour_generator(z=padded, line_type="Separate").lines(level):
        line = (line - 3 + 0.5) / dots
        if len(line) > 3 and abs(_area(line)) > SPECK:
            outlines.append(_fit_closed(_even(line)))
    return outlines


def pen_width(outlines: list[Outline]) -> float:
    """A line twice as long has twice the area and twice the edge, so their ratio is its width."""
    area = sum(_area(outline[::3]) for outline in outlines)
    edge = sum(np.hypot(*(np.roll(outline[::3], -1, axis=0) - outline[::3]).T).sum() for outline in outlines)
    return float(abs(2 * area / edge))


def _area(line: np.ndarray) -> float:
    x, y = line.T
    return float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2


def _even(line: np.ndarray) -> np.ndarray:
    """The same closed line with evenly spaced points, the last one is not repeated."""
    along = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(line, axis=0).T))])
    places = np.linspace(0, along[-1], max(12, round(along[-1] / STEP)), endpoint=False)
    return np.stack([np.interp(places, along, axis) for axis in line.T], axis=1)


def _fit_closed(points: np.ndarray) -> Outline:
    count = len(points)
    sharp = _corners(points)
    # Without corners any two opposite points will do, the curve stays smooth in them.
    knots = sharp if len(sharp) else np.array([0, count // 2])
    pieces = []
    for start, end in zip(knots, np.append(knots[1:], knots[0] + count), strict=True):
        piece = points[np.arange(start, end + 1) % count]
        if len(sharp):
            tangents = _direction(piece[:4]), -_direction(piece[-4:])
        else:
            tangents = tuple(
                sign * _direction(points[np.arange(knot - 2, knot + 3) % count])
                for sign, knot in ((1, start), (-1, end))
            )
        pieces += _fit(piece, *tangents)
    return np.concatenate([curve[:3] for curve in pieces])


def _corners(points: np.ndarray) -> np.ndarray:
    reach = 3
    before = points - np.roll(points, reach, axis=0)
    after = np.roll(points, -reach, axis=0) - points
    cross = before[:, 0] * after[:, 1] - before[:, 1] * after[:, 0]
    turn = np.abs(np.arctan2(cross, (before * after).sum(axis=1)))
    near = np.max([np.roll(turn, shift) for shift in range(-reach, reach + 1)], axis=0)
    return np.flatnonzero((turn > SHARP) & (turn == near))


def _direction(points: np.ndarray) -> np.ndarray:
    way = points[-1] - points[0]
    return way / max(np.hypot(*way), 1e-9)


def _fit(points: np.ndarray, start: np.ndarray, end: np.ndarray) -> list[np.ndarray]:
    """Philip Schneider's method: fit one cubic curve, and split where it misses the most."""
    if len(points) < 4:
        return [_straight(points, start, end)]
    along = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(points, axis=0).T))])
    t = along / along[-1]
    for _ in range(4):
        curve = _least_squares(points, t, start, end)
        miss = ((_at(curve, t) - points) ** 2).sum(axis=1)
        worst = int(miss.argmax())
        if miss[worst] < TOLERANCE**2:
            return [curve]
        if miss[worst] > (6 * TOLERANCE) ** 2:
            break
        t = _closer(curve, points, t)
    middle = min(max(worst, 2), len(points) - 3)
    tangent = _direction(points[max(middle - 2, 0) : middle + 3])
    return _fit(points[: middle + 1], start, -tangent) + _fit(points[middle:], tangent, end)


def _straight(points: np.ndarray, start: np.ndarray, end: np.ndarray) -> np.ndarray:
    a, b = points[0], points[-1]
    reach = np.hypot(*(b - a)) / 3
    return np.array([a, a + start * reach, b + end * reach, b])


def _weights(t: np.ndarray) -> np.ndarray:
    s = 1 - t
    return np.stack([s**3, 3 * s * s * t, 3 * s * t * t, t**3], axis=1)


def _at(curve: np.ndarray, t: np.ndarray) -> np.ndarray:
    return _weights(t) @ curve


def _least_squares(points: np.ndarray, t: np.ndarray, start: np.ndarray, end: np.ndarray) -> np.ndarray:
    weights = _weights(t)
    a, b = points[0], points[-1]
    rest = points - (weights[:, :2].sum(axis=1)[:, None] * a + weights[:, 2:].sum(axis=1)[:, None] * b)
    first, second = weights[:, 1:2] * start, weights[:, 2:3] * end
    c11, c12, c22 = (first * first).sum(), (first * second).sum(), (second * second).sum()
    x1, x2 = (first * rest).sum(), (second * rest).sum()
    det = c11 * c22 - c12 * c12
    size = np.hypot(*(b - a))
    if det < 1e-12:
        return _straight(points, start, end)
    left, right = (x1 * c22 - x2 * c12) / det, (c11 * x2 - c12 * x1) / det
    if min(left, right) < 0.01 * size or max(left, right) > 3 * max(size, STEP):
        return _straight(points, start, end)
    return np.array([a, a + start * left, b + end * right, b])


def _closer(curve: np.ndarray, points: np.ndarray, t: np.ndarray) -> np.ndarray:
    """One step of Newton's method towards the nearest place on the curve for every point."""
    s = 1 - t
    p0, p1, p2, p3 = curve
    speed = 3 * (np.outer(s * s, p1 - p0) + np.outer(2 * s * t, p2 - p1) + np.outer(t * t, p3 - p2))
    bend = 6 * (np.outer(s, p2 - 2 * p1 + p0) + np.outer(t, p3 - 2 * p2 + p1))
    away = _at(curve, t) - points
    slope = (speed * speed).sum(axis=1) + (away * bend).sum(axis=1)
    step = np.divide((away * speed).sum(axis=1), slope, out=np.zeros_like(t), where=np.abs(slope) > 1e-12)
    return np.maximum.accumulate(np.clip(t - step, 0, 1))
