"""Makes the example the site starts with: two photos, the letters read from them and the font."""

import json
from pathlib import Path

import numpy as np
from hand import Shot, fill_in, photograph
from PIL import Image

from handfont.app import pack
from handfont.font import build_font
from handfont.layout import SHEETS
from handfont.picture import open_picture
from handfont.reader import read_sheet

FOLDER = Path(__file__).parents[2] / "frontend" / "public" / "example"


def main() -> None:
    FOLDER.mkdir(parents=True, exist_ok=True)
    glyphs, pens = [], []
    for sheet in range(len(SHEETS)):
        random = np.random.default_rng(7 + sheet)
        photo = Image.fromarray(photograph(fill_in(sheet, Shot(), random), Shot(), random))
        path = FOLDER / f"sheet-{sheet + 1}.jpg"
        photo.resize((1800, 2400), Image.Resampling.LANCZOS).save(path, quality=80)
        photo.resize((270, 360), Image.Resampling.LANCZOS).save(FOLDER / f"thumb-{sheet + 1}.jpg", quality=82)
        reading = read_sheet(open_picture(path.read_bytes()))
        glyphs += reading.glyphs
        pens.append(reading.pen)
        print(f"{path.name}: {len(reading.glyphs)} of {len(SHEETS[sheet].boxes)} boxes")
    letters = [
        {"char": glyph.box.char, "version": glyph.box.version, "outlines": pack(glyph.outlines)}
        for glyph in glyphs
    ]
    hand = {"pen": round(float(np.mean(pens)), 2), "glyphs": letters}
    (FOLDER / "hand.json").write_text(json.dumps(hand, ensure_ascii=False, separators=(",", ":")))
    (FOLDER / "hand.ttf").write_bytes(build_font("Example Hand", glyphs))


if __name__ == "__main__":
    main()
