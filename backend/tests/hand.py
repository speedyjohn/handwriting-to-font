"""Fills in the sheets with a made-up handwriting and takes photos of them, so the tests know the answer."""

from dataclasses import dataclass

import cv2
import numpy as np
import pypdfium2
from letters import LETTERS

from handfont.layout import BASELINE, PAGE, SHEETS, box_corner
from handfont.sheet import draw_sheets

# Pixels in a millimetre of the flat sheet.
DOTS = 12
PHOTO = (2250, 3000)
SLANT = 0.1


@dataclass(frozen=True)
class Shot:
    ink: tuple[int, int, int] = (30, 36, 74)
    pen: float = 0.62
    # Where the corners of the sheet land on the photo, as fractions.
    corners: tuple[tuple[float, float], ...] = ((0.06, 0.05), (0.95, 0.035), (0.975, 0.965), (0.03, 0.95))
    desk: tuple[int, int, int] = (128, 98, 74)
    shade: float = 0.35
    noise: float = 3.5
    # How far the paper bulges, in millimetres.
    bend: float = 1.6
    grey: bool = False


def way_of_pen(char: str) -> list[np.ndarray]:
    """Dense points along every stroke of a letter, in millimetres, y up."""
    strokes = []
    for stroke in LETTERS[char].split("/"):
        pieces: list[list[tuple[float, float]]] = [[]]
        for word in stroke.split():
            x, y = map(float, word.rstrip("!").split(","))
            pieces[-1].append((x, y))
            if word.endswith("!"):
                pieces.append([(x, y)])
        strokes.append(np.concatenate([_spline(np.array(p)) for p in pieces if len(p) > 1]))
    return strokes


def _spline(points: np.ndarray) -> np.ndarray:
    """A centripetal Catmull-Rom curve: it goes through all the points and never loops between them."""
    if len(points) == 2:
        return points[0] + np.linspace(0, 1, 24)[:, None] * (points[1] - points[0])
    points = np.vstack([2 * points[0] - points[1], points, 2 * points[-1] - points[-2]])
    curve = []
    for a, b, c, d in zip(points, points[1:], points[2:], points[3:], strict=False):
        t0 = 0.0
        t1, t2, t3 = np.cumsum([np.hypot(*(q - p)) ** 0.5 for p, q in ((a, b), (b, c), (c, d))])
        t = np.linspace(t1, t2, 24)[:, None]
        ab, bc, cd = (
            ((q1 - t) * p + (t - q0) * q) / (q1 - q0)
            for p, q, q0, q1 in ((a, b, t0, t1), (b, c, t1, t2), (c, d, t2, t3))
        )
        abc, bcd = ((t2 - t) * ab + t * bc) / t2, ((t3 - t) * bc + (t - t1) * cd) / (t3 - t1)
        curve.append(((t2 - t) * abc + (t - t1) * bcd) / (t2 - t1))
    return np.concatenate(curve)


def smooth_noise(count: int, step: int, random: np.random.Generator) -> np.ndarray:
    noise = np.convolve(random.normal(size=count + 4 * step), np.hanning(2 * step + 1), "same")
    return noise[2 * step : 2 * step + count] / np.sqrt(0.75 * step)


def write(sheet: int, pen: float, random: np.random.Generator, skip: str = "") -> np.ndarray:
    """The ink of a filled in sheet, from 0 to 1."""
    ink = np.zeros((round(PAGE[1] * DOTS), round(PAGE[0] * DOTS)), dtype=np.float32)
    for index, box in enumerate(SHEETS[sheet].boxes):
        if box.char in skip:
            continue
        left, top = box_corner(index)
        size, turn = random.normal(1, 0.025), random.normal(0, 0.02)
        strokes = way_of_pen(box.char)
        width = max(stroke[:, 0].max() for stroke in strokes)
        start = np.array([left + (19 - width) / 2 + random.normal(0, 0.5) + 0.8, top + BASELINE])
        for stroke in strokes:
            x, y = stroke.T * size
            points = np.stack([x + y * (SLANT + turn), -(y - x * turn)], axis=1) + start
            for axis in (0, 1):
                points[:, axis] += smooth_noise(len(points), 18, random) * 0.09
            thick = pen * (1 + smooth_noise(len(points), 14, random) * 0.07)
            dots = np.round(points * DOTS * 16).astype(int)
            for a, b, width_here in zip(dots, dots[1:], thick, strict=False):
                cv2.line(ink, a.tolist(), b.tolist(), 1, max(1, round(width_here * DOTS)), cv2.LINE_AA, 4)
    return cv2.GaussianBlur(ink, (0, 0), 0.8)


def fill_in(sheet: int, shot: Shot, random: np.random.Generator, skip: str = "") -> np.ndarray:
    """A flat scan of the filled in sheet."""
    page = pypdfium2.PdfDocument(draw_sheets())[sheet].render(scale=DOTS * 25.4 / 72).to_numpy()[..., 2::-1]
    size = round(PAGE[0] * DOTS), round(PAGE[1] * DOTS)
    paper = cv2.resize(page, size, interpolation=cv2.INTER_AREA).astype(np.float32)
    if shot.grey:
        paper[:] = paper.mean(axis=2, keepdims=True)
    paper *= np.array([0.965, 0.955, 0.93], dtype=np.float32)
    ink = write(sheet, shot.pen, random, skip)[..., None]
    return paper * (1 - ink) + np.array(shot.ink, dtype=np.float32) * ink


def photograph(flat: np.ndarray, shot: Shot, random: np.random.Generator) -> np.ndarray:
    """The sheet on a desk, bent, from an angle, in uneven light and with camera noise."""
    width, height = PHOTO
    x, y = np.meshgrid(
        np.linspace(0, 1, width, dtype=np.float32), np.linspace(0, 1, height, dtype=np.float32)
    )
    corners = np.array(shot.corners, dtype=np.float32) * PHOTO
    sheet = np.array([(0, 0), (1, 0), (1, 1), (0, 1)], dtype=np.float32)
    to_sheet = cv2.getPerspectiveTransform(corners.astype(np.float32), sheet)
    places = cv2.perspectiveTransform(np.stack([x * width, y * height], axis=2).reshape(1, -1, 2), to_sheet)
    u, v = places.reshape(height, width, 2).transpose(2, 0, 1)
    bulge = shot.bend * DOTS
    from_x = u * flat.shape[1] + bulge * np.sin(np.pi * v) * (u - 0.3)
    from_y = v * flat.shape[0] + bulge * np.sin(np.pi * u * 1.3) * (1 - 0.4 * v)
    seen = cv2.remap(
        flat,
        from_x.astype(np.float32),
        from_y.astype(np.float32),
        cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE,
    )
    cover = ((u > 0) & (u < 1) & (v > 0) & (v < 1)).astype(np.float32)

    grain = cv2.resize(
        random.normal(size=(height // 6, 18)).astype(np.float32), PHOTO, interpolation=cv2.INTER_CUBIC
    )
    desk = np.array(shot.desk, dtype=np.float32) * (1 + 0.06 * grain)[..., None]
    shadow = cv2.GaussianBlur(np.roll(cover, (22, 16), axis=(0, 1)), (0, 0), 20)
    desk *= (1 - 0.5 * shadow)[..., None]
    pixels = desk * (1 - cover[..., None]) + seen * cover[..., None]

    # Somebody holds the phone, so a soft shadow falls into the corner.
    hand = 1 / (1 + np.exp(-((x + y * 0.7) - 1.42) * 22))
    light = 1.04 - shot.shade * np.clip(x * 0.6 + y * 0.8 - 0.25, 0, 1)
    pixels *= (light * (1 - 0.6 * shot.shade * hand))[..., None]
    pixels = cv2.GaussianBlur(pixels, (0, 0), 1.0)
    pixels += random.normal(scale=shot.noise, size=(height, width, 1)) + random.normal(
        scale=shot.noise / 2, size=pixels.shape
    )
    return np.clip(pixels, 0, 255).astype(np.uint8)
