"""Decides how close letters stand to each other."""

from dataclasses import dataclass

import numpy as np

from .outline import Outline

# How far apart two letters should look, in font units.
GAP = 104
# No two letters come closer than this anywhere.
NEAREST = 66
THINNEST = 24
# Letters are compared in horizontal bands this tall.
BAND = 20
BOTTOM, TOP = -340, 960
# Room further than this from an edge looks just as empty.
FAR = 130
# How much the narrowest place between two letters outweighs the wide ones. Smaller is stricter.
SOFTNESS = 55


@dataclass
class Spacing:
    left: np.ndarray
    right: np.ndarray
    # What to add between every two letters, on top of their own margins.
    kerning: np.ndarray


def space(letters: list[list[Outline]], usual: np.ndarray) -> Spacing:
    """Margins and kerning. "usual" marks the letters that make up most of a text, margins suit them best."""
    before, after = (np.array(sides) for sides in zip(*(_sides(letter) for letter in letters), strict=True))
    # An average distance between two edges where near places count more than far ones. The gap that is
    # added between the letters only shifts it, so the right gap follows directly.
    closeness = np.exp(-after / SOFTNESS) @ np.exp(-before / SOFTNESS).T
    needed = GAP + SOFTNESS * np.log(closeness / before.shape[1])
    needed = np.maximum(needed, NEAREST - (after[:, None] + before).min(axis=2))

    if not usual.any():
        usual = np.ones(len(letters), dtype=bool)
    middle = needed[np.ix_(usual, usual)].mean() / 2
    # Next to a space only margins count, so they never get too thin. Kerning takes care of the rest.
    right = np.maximum(needed[:, usual].mean(axis=1) - middle, THINNEST)
    left = np.maximum(needed[usual].mean(axis=0) - middle, THINNEST)
    return Spacing(left, right, needed - right[:, None] - left)


def _sides(letter: list[Outline]) -> tuple[np.ndarray, np.ndarray]:
    """How far the letter is from its own left and right edge, for every band."""
    x, y = sample(letter).T
    count = (TOP - BOTTOM) // BAND
    band = np.clip((y - BOTTOM) // BAND, 0, count - 1).astype(int)
    before, after = np.full(count, 1e4), np.full(count, 1e4)
    np.minimum.at(before, band, x - x.min())
    np.minimum.at(after, band, x.max() - x)
    # A letter also takes up some room above and below itself, less and less with the distance.
    away = np.abs(np.arange(count)[:, None] - np.arange(count)) * BAND
    return tuple(np.minimum((side + away).min(axis=1), FAR) for side in (before, after))


def sample(letter: list[Outline]) -> np.ndarray:
    """Points along the outlines."""
    t = np.linspace(0, 1, 24, endpoint=False)[:, None, None]
    curves = []
    for outline in letter:
        a, b, c = outline[::3], outline[1::3], outline[2::3]
        d = np.roll(a, -1, axis=0)
        s = 1 - t
        curves.append(s**3 * a + 3 * s * s * t * b + 3 * s * t * t * c + t**3 * d)
    return np.concatenate([curve.swapaxes(0, 1).reshape(-1, 2) for curve in curves])
