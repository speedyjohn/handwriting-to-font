"""Draws the sheets to print and fill in."""

from pathlib import Path

import cv2
from fpdf import FPDF

from .layout import (
    BASELINE,
    CELL,
    COLUMNS,
    GRID,
    LABEL,
    MARKER,
    MARKERS,
    PAGE,
    ROWS,
    SHEETS,
    X_HEIGHT,
    Sheet,
    box_corner,
)

MARKER_SET = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
LABEL_FONT = Path(__file__).with_name("label.ttf")
# Pale enough to fall out when the photo is read, even from a black and white printer.
LINE = (176, 208, 236)
TEXT = (70, 80, 100)


def draw_sheets() -> bytes:
    pdf = FPDF(format="A4")
    pdf.set_title("Handwriting sheets")
    pdf.set_auto_page_break(False)
    pdf.set_margin(0)
    pdf.add_font("Label", fname=LABEL_FONT)
    for number, sheet in enumerate(SHEETS):
        pdf.add_page()
        _draw_markers(pdf, number)
        _draw_grid(pdf, sheet)
        _draw_words(pdf, number, sheet)
    return bytes(pdf.output())


def _draw_markers(pdf: FPDF, number: int) -> None:
    pdf.set_fill_color(0)
    for corner, (left, top) in enumerate(MARKERS):
        bits = cv2.aruco.generateImageMarker(MARKER_SET, number * len(MARKERS) + corner, 6)
        side = MARKER / len(bits)
        pdf.rect(left, top, MARKER, MARKER, "F")
        pdf.set_fill_color(255)
        for y, x in zip(*bits.nonzero(), strict=True):
            pdf.rect(left + x * side, top + y * side, side, side, "F")
        pdf.set_fill_color(0)


def _draw_grid(pdf: FPDF, sheet: Sheet) -> None:
    left, top = GRID
    right, bottom = left + COLUMNS * CELL, top + ROWS * CELL
    pdf.set_draw_color(*LINE)
    pdf.set_line_width(0.3)
    for column in range(COLUMNS + 1):
        pdf.line(left + column * CELL, top, left + column * CELL, bottom)
    for row in range(ROWS + 1):
        pdf.line(left, top + row * CELL, right, top + row * CELL)
    pdf.set_line_width(0.15)
    for row in range(ROWS):
        for height in (BASELINE, BASELINE - X_HEIGHT):
            pdf.line(left, top + row * CELL + height, right, top + row * CELL + height)

    pdf.set_font("Label", size=8.5)
    pdf.set_text_color(*TEXT)
    for index, box in enumerate(sheet.boxes):
        x, y = box_corner(index)
        pdf.set_xy(x, y + 0.2)
        pdf.cell(LABEL[0], LABEL[1] - 0.2, box.char, align="C")


def _draw_words(pdf: FPDF, number: int, sheet: Sheet) -> None:
    width = PAGE[0] - 2 * (MARKERS[0][0] + MARKER + 5)
    left = (PAGE[0] - width) / 2
    pdf.set_text_color(30, 34, 44)
    pdf.set_font("Label", size=12)
    pdf.set_xy(left, MARKERS[0][1])
    pdf.cell(width, 5, sheet.title)
    pdf.set_font("Label", size=8)
    pdf.set_text_color(*TEXT)
    pdf.set_xy(left, MARKERS[0][1] + 5.6)
    pdf.multi_cell(
        width,
        3.7,
        "Use a dark pen, not a pencil. Letters stand on the lower line, small ones reach the upper line.\n"
        "Two boxes mean two versions: write the letter twice, the font takes turns. Empty boxes are fine.",
    )
    pdf.set_xy(left, MARKERS[2][1] + 3.7)
    pdf.cell(width, 3.7, "Take the photo from above, with all four black squares in it.")
    pdf.set_xy(left, MARKERS[2][1] + 3.7)
    pdf.cell(width, 3.7, f"Sheet {number + 1} of {len(SHEETS)}", align="R")
