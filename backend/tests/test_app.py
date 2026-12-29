from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from fontTools.ttLib import TTFont
from PIL import Image

from handfont import cli
from handfont.app import MAX_BYTES, app

client = TestClient(app)
STROKE = [0, 0, 0, 0, 0, 700, 0, 700, 60, 700, 60, 0]


def encode(image: Image.Image, kind: str = "PNG") -> bytes:
    buffer = BytesIO()
    image.save(buffer, kind)
    return buffer.getvalue()


def post(path: str, picture: bytes):
    return client.post(path, files={"picture": ("a.png", picture)})


def test_sheets():
    response = client.get("/api/sheets.pdf")
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")


def test_from_photo_to_font(photos):
    response = post("/api/read", encode(Image.fromarray(photos[0]).resize((1500, 2000)), "JPEG"))
    assert response.status_code == 200
    sheet = response.json()
    assert (sheet["sheet"], sheet["boxes"], len(sheet["glyphs"])) == (0, 130, 130)
    response = client.post("/api/font", json={"name": "Anna", "glyphs": sheet["glyphs"]})
    assert response.headers["content-type"] == "font/ttf"
    assert ord("a") in TTFont(BytesIO(response.content)).getBestCmap()


def test_drawing():
    image = Image.new("RGB", (190, 190), "white")
    image.paste("black", (80, 60, 90, 140))
    (outline,) = post("/api/draw", encode(image)).json()["outlines"]
    assert max(outline[1::2]) == pytest.approx(700, abs=20)
    assert post("/api/draw", encode(Image.new("RGB", (190, 190), "white"))).status_code == 422


@pytest.mark.parametrize("path", ["/api/read", "/api/draw"])
@pytest.mark.parametrize("picture", [b"", b"not a picture", encode(Image.linear_gradient("L"))[:60]])
def test_broken_picture(path, picture):
    response = post(path, picture)
    assert response.status_code == 422
    assert "not a picture" in response.json()["detail"]


def test_picture_without_a_sheet():
    assert "No sheet found" in post("/api/read", encode(Image.new("RGB", (400, 1)))).json()["detail"]


def test_picture_too_large():
    assert post("/api/read", b"0" * (MAX_BYTES + 1)).status_code == 413


@pytest.mark.parametrize(
    "change",
    [
        {"name": ""},
        {"name": "  "},
        {"name": "two\nlines"},
        {"gap": 5000},
        {"glyphs": []},
        {"glyphs": [{"char": "a", "version": 2, "outlines": [STROKE]}]},
        {"glyphs": [{"char": "漢", "version": 0, "outlines": [STROKE]}]},
        {"glyphs": [{"char": "a", "version": 0, "outlines": [STROKE[:-1]]}]},
        {"glyphs": [{"char": "a", "version": 0, "outlines": [[10**9] * 6]}]},
        {"glyphs": [{"char": "a", "version": 0, "outlines": []}]},
    ],
)
def test_bad_font_order(change):
    order = {"name": "Anna", "glyphs": [{"char": "a", "version": 0, "outlines": [STROKE]}]}
    assert client.post("/api/font", json=order).status_code == 200
    assert client.post("/api/font", json=order | change).status_code == 422


def test_flat_shapes_do_not_break_it():
    order = {"name": "Dot", "glyphs": [{"char": "a", "version": 0, "outlines": [[5] * 6]}]}
    assert client.post("/api/font", json=order).status_code == 200


def test_command_line(photos, tmp_path, monkeypatch, capsys):
    paths = [tmp_path / f"{index}.jpg" for index in range(len(photos))]
    for path, photo in zip(paths, photos, strict=True):
        Image.fromarray(photo).save(path)
    font, sheets = tmp_path / "anna.ttf", tmp_path / "sheets.pdf"
    monkeypatch.setattr("sys.argv", ["x", *map(str, paths), "-o", str(font), "--sheets", str(sheets)])
    cli.main()
    assert "130 of 130 boxes" in capsys.readouterr().out
    assert sheets.read_bytes().startswith(b"%PDF")
    assert {ord("a"), ord("ң")} <= set(TTFont(font).getBestCmap())
