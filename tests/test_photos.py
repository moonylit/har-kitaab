import pytest
from PIL import Image

from har_kitaab.photos import PHOTOS, make_photo, paper_light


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


def test_light_is_measured_on_the_paper_and_not_on_the_print():
    page = Image.new("L", (100, 100), 240)
    page.paste(0, (0, 0, 60, 100))

    assert paper_light(page) == 240
