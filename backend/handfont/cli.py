import argparse
from pathlib import Path

from .font import build_font
from .layout import SHEETS
from .picture import BadPicture, open_picture
from .reader import read_sheet
from .sheet import draw_sheets


def main() -> None:
    parser = argparse.ArgumentParser(description="Turn photos of your handwriting into a font.")
    parser.add_argument("photos", type=Path, nargs="*", help="photos of the filled in sheets")
    parser.add_argument("--sheets", type=Path, metavar="PDF", help="save the empty sheets to print")
    parser.add_argument("--name", default="My Hand", help="what the font is called")
    parser.add_argument("-o", "--output", type=Path, help="where to save the font")
    args = parser.parse_args()
    if not args.photos and not args.sheets:
        parser.error("Give some photos, or --sheets to get the sheets.")

    if args.sheets:
        args.sheets.write_bytes(draw_sheets())
        print(f"Saved {args.sheets}")
    if not args.photos:
        return

    glyphs = {}
    for photo in args.photos:
        try:
            reading = read_sheet(open_picture(photo.read_bytes()))
        except (BadPicture, OSError) as error:
            parser.error(f"{photo}: {error}")
        glyphs |= {glyph.box: glyph for glyph in reading.glyphs}
        sheet = SHEETS[reading.sheet]
        print(f"{photo}: {sheet.title}, {len(reading.glyphs)} of {len(sheet.boxes)} boxes")
    output = args.output or Path(f"{args.name}.ttf")
    output.write_bytes(build_font(args.name, list(glyphs.values())))
    print(f"Saved {output}")


if __name__ == "__main__":
    main()
