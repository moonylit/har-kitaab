import pytest
from PIL import Image

from har_kitaab import book, reader
from har_kitaab.photos import PHOTOS, make_photo, paper_light

LIGHTS = {"straight": True, "tilted": True, "low light": False}


@pytest.fixture(scope="module")
def photos():
    """A small white page, photographed in each of the three ways."""
    clean = Image.new("RGB", (165, 234), "white")
    return {look.name: make_photo(clean, look, (225, 300)) for look in PHOTOS.values()}


def test_a_photo_shows_the_desk_around_a_repeatable_page(photos):
    look = PHOTOS["p2"]
    again = make_photo(Image.new("RGB", (165, 234), "white"), look, (225, 300))

    assert again.tobytes() == photos["tilted"].tobytes()
    assert max(again.getpixel((3, 3))) < 100 < min(again.getpixel((120, 150)))


@pytest.mark.parametrize("name", LIGHTS)
def test_only_the_photo_in_low_light_is_too_dark(photos, tmp_path, name):
    path = tmp_path / "photo.png"
    photos[name].save(path)

    assert (book.too_dark([path]) == []) is LIGHTS[name]


def test_a_dark_photo_is_stopped_with_its_name_and_what_to_do(tmp_path):
    bright, dark = tmp_path / "bright.png", tmp_path / "dark.png"
    Image.new("L", (20, 20), 250).save(bright)
    Image.new("L", (20, 20), 60).save(dark)

    book.refuse_dark([bright])
    with pytest.raises(reader.ReadingError, match=r"dark\.png.*more light"):
        book.refuse_dark([bright, dark])


def test_light_is_measured_on_the_paper_and_not_on_the_print():
    page = Image.new("L", (100, 100), 240)
    page.paste(0, (0, 0, 60, 100))

    assert paper_light(page) == 240
