import numpy as np
import pytest
from hand import Shot, fill_in, photograph

from handfont.layout import SHEETS
from handfont.reader import Reading, read_sheet


def take_photo(sheet: int, shot: Shot, seed: int = 1, skip: str = "") -> np.ndarray:
    random = np.random.default_rng(seed)
    return photograph(fill_in(sheet, shot, random, skip), shot, random)


@pytest.fixture(scope="session")
def photos() -> list[np.ndarray]:
    return [take_photo(sheet, Shot(), seed=sheet) for sheet in range(len(SHEETS))]


@pytest.fixture(scope="session")
def readings(photos) -> list[Reading]:
    return [read_sheet(photo) for photo in photos]
