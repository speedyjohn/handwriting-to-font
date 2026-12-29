from io import BytesIO

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_PIXELS = 50_000_000


class BadPicture(ValueError):
    """The file can't be read, or there is no filled in sheet in it."""


def open_picture(data: bytes) -> np.ndarray:
    """The pixels of a picture the right way up, transparent areas are white."""
    try:
        image = Image.open(BytesIO(data))
        if image.width * image.height > MAX_PIXELS:
            raise BadPicture("The picture is larger than 50 megapixels.")
        image = ImageOps.exif_transpose(image).convert("RGBA")
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError, ValueError) as error:
        if isinstance(error, BadPicture):
            raise
        raise BadPicture("This file is not a picture, or it is damaged.") from error
    white = Image.new("RGBA", image.size, "white")
    return np.asarray(Image.alpha_composite(white, image).convert("RGB"))
