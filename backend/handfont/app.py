from pathlib import Path
from typing import Annotated, Literal

import numpy as np
from fastapi import FastAPI, File, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import AfterValidator, BaseModel, Field

from .font import NoLetters, build_font
from .layout import SHEETS, Box
from .outline import Outline
from .picture import BadPicture, open_picture
from .reader import Glyph, read_drawing, read_sheet
from .sheet import draw_sheets

FRONTEND = Path(__file__).parents[2] / "frontend" / "dist"
# Vercel rejects bodies over 4.5 MB before they get here.
MAX_BYTES = 4_000_000
CHARS = {box.char for sheet in SHEETS for box in sheet.boxes}


def _known(char: str) -> str:
    if char not in CHARS:
        raise ValueError("there is no such letter on the sheets")
    return char


def _whole_curves(numbers: list[int]) -> list[int]:
    if len(numbers) % 6:
        raise ValueError("an outline is made of points with two handles")
    return numbers


Coordinate = Annotated[int, Field(ge=-4000, le=4000)]
# x and y of a point, of its two handles, of the next point and so on. In font units, y up.
OutlineData = Annotated[list[Coordinate], Field(min_length=6, max_length=6000), AfterValidator(_whole_curves)]


class GlyphData(BaseModel):
    char: Annotated[str, AfterValidator(_known)]
    version: Literal[0, 1]
    outlines: Annotated[list[OutlineData], Field(min_length=1, max_length=60)]


class SheetOut(BaseModel):
    sheet: int
    boxes: int
    pen: float
    glyphs: list[GlyphData]


class DrawingOut(BaseModel):
    outlines: list[OutlineData]


class FontIn(BaseModel):
    name: Annotated[
        str, Field(min_length=1, max_length=40, pattern=r"^[^\x00-\x1f]*[^\x00-\x20][^\x00-\x1f]*$")
    ]
    gap: Annotated[float, Field(ge=-60, le=200)] = 0
    glyphs: Annotated[list[GlyphData], Field(max_length=sum(len(sheet.boxes) for sheet in SHEETS))]


app = FastAPI(title="Handwriting to Font", docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/api/sheets.pdf")
def sheets() -> Response:
    headers = {"Content-Disposition": 'inline; filename="handwriting-sheets.pdf"'}
    return Response(draw_sheets(), media_type="application/pdf", headers=headers)


@app.post("/api/read")
def read(picture: Annotated[UploadFile, File()]) -> SheetOut:
    """The letters from a photo of a filled in sheet."""
    try:
        reading = read_sheet(_pixels(picture))
    except BadPicture as error:
        raise HTTPException(422, str(error)) from error
    return SheetOut(
        sheet=reading.sheet,
        boxes=len(SHEETS[reading.sheet].boxes),
        pen=round(reading.pen, 2),
        glyphs=[
            GlyphData(char=glyph.box.char, version=glyph.box.version, outlines=pack(glyph.outlines))
            for glyph in reading.glyphs
        ],
    )


@app.post("/api/draw")
def draw(picture: Annotated[UploadFile, File()]) -> DrawingOut:
    """The outline of one letter drawn on the screen."""
    try:
        return DrawingOut(outlines=pack(read_drawing(_pixels(picture))))
    except BadPicture as error:
        raise HTTPException(422, str(error)) from error


@app.post("/api/font")
def font(order: FontIn) -> Response:
    glyphs = [
        Glyph(
            Box(glyph.char, glyph.version),
            [np.reshape(line, (-1, 2)).astype(float) for line in glyph.outlines],
        )
        for glyph in order.glyphs
    ]
    try:
        return Response(build_font(order.name.strip(), glyphs, order.gap), media_type="font/ttf")
    except NoLetters as error:
        raise HTTPException(422, str(error)) from error


def _pixels(picture: UploadFile) -> np.ndarray:
    data = picture.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "The picture is larger than 4 MB.")
    return open_picture(data)


def pack(outlines: list[Outline]) -> list[list[int]]:
    return [outline.round().astype(int).ravel().tolist() for outline in outlines]


if FRONTEND.is_dir():
    # Locally the server hosts the frontend itself, on Vercel the CDN does it.
    @app.get("/{path:path}", include_in_schema=False)
    async def frontend(path: str) -> FileResponse:
        file = (FRONTEND / path).resolve()
        is_asset = file.is_relative_to(FRONTEND.resolve()) and file.is_file()
        return FileResponse(file if is_asset else FRONTEND / "index.html")
