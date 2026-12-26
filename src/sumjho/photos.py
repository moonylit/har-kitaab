"""Photos like those of a phone, made from clean pages, and how light a photo is."""

import random
from dataclasses import dataclass

from PIL import Image, ImageChops, ImageFilter

PHOTO_SIZE = (2250, 3000)
DESK = (92, 66, 48)
PAPER_SHARE = 0.9


@dataclass(frozen=True)
class Look:
    """Corners are the page's in the photo, clockwise from the top left."""

    name: str
    corners: tuple[tuple[int, int], ...]
    light: tuple[int, int]
    tint: tuple[float, float, float]
    blur: float
    noise: float
    quality: int
    seed: int


PHOTOS = {
    "p1": Look(
        "straight",
        ((150, 170), (2110, 150), (2130, 2850), (140, 2870)),
        light=(150, 240),
        tint=(1, 0.98, 0.93),
        blur=1.2,
        noise=0.15,
        quality=80,
        seed=0,
    ),
    "p2": Look(
        "tilted",
        ((420, 330), (2010, 90), (2180, 2560), (130, 2890)),
        light=(120, 235),
        tint=(1, 0.96, 0.88),
        blur=1.4,
        noise=0.2,
        quality=75,
        seed=1,
    ),
    "p5": Look(
        "low light",
        ((210, 200), (2060, 260), (2120, 2820), (120, 2790)),
        light=(35, 110),
        tint=(1, 0.9, 0.72),
        blur=1.9,
        noise=0.35,
        quality=65,
        seed=2,
    ),
}


def _solve(rows: list[list[float]]) -> list[float]:
    """Gauss-Jordan elimination; the last number of each row is the right side."""
    rows = [list(row) for row in rows]
    for i in range(len(rows)):
        best = max(range(i, len(rows)), key=lambda r: abs(rows[r][i]))
        rows[i], rows[best] = rows[best], rows[i]
        rows[i] = [value / rows[i][i] for value in rows[i]]
        for r in range(len(rows)):
            if r != i:
                rows[r] = [
                    a - rows[r][i] * b for a, b in zip(rows[r], rows[i], strict=True)
                ]
    return [row[-1] for row in rows]


def _lay_on_desk(
    clean: Image.Image, corners: list[tuple[float, float]], size: tuple[int, int]
) -> Image.Image:
    width, height = clean.size
    ends = [(0, 0), (width, 0), (width, height), (0, height)]
    rows = []
    for (x, y), (u, v) in zip(corners, ends, strict=True):
        rows.append([x, y, 1, 0, 0, 0, -u * x, -u * y, u])
        rows.append([0, 0, 0, x, y, 1, -v * x, -v * y, v])
    how = (size, Image.Transform.PERSPECTIVE, _solve(rows), Image.Resampling.BICUBIC)
    mask = Image.new("L", clean.size, 255).transform(*how)
    page = clean.convert("RGB").transform(*how)
    return Image.composite(page, Image.new("RGB", size, DESK), mask)


def _with_light(photo: Image.Image, look: Look) -> Image.Image:
    """Brightest near one point, darker away from it, with the colour of the lamp."""
    width, height = photo.size
    left, top = width * 2 // 15, height // 15
    dark, bright = look.light
    shade = (
        Image.radial_gradient("L")
        .resize((width * 2, height * 2))
        .crop((left, top, left + width, top + height))
        .point(lambda v: int(bright - v * (bright - dark) / 255))
    )
    bands = [
        ImageChops.multiply(band, shade.point(lambda v, tint=tint: int(v * tint)))
        for band, tint in zip(photo.split(), look.tint, strict=True)
    ]
    return Image.merge("RGB", bands)


def _with_noise(photo: Image.Image, look: Look) -> Image.Image:
    chance = random.Random(look.seed)
    width, height = photo.size
    bands = []
    for band in photo.split():
        grain = (
            Image.frombytes("L", photo.size, chance.randbytes(width * height))
            .filter(ImageFilter.GaussianBlur(0.7))
            .point(lambda v: max(0, min(255, int(128 + (v - 128) * look.noise))))
        )
        bands.append(ImageChops.add(band, grain, 1, -128))
    return Image.merge("RGB", bands)


def make_photo(
    clean: Image.Image, look: Look, size: tuple[int, int] = PHOTO_SIZE
) -> Image.Image:
    """The page on a desk, unevenly lit, blurred and noisy; the same every time."""
    scale = size[0] / PHOTO_SIZE[0]
    corners = [(x * scale, y * scale) for x, y in look.corners]
    lit = _with_light(_lay_on_desk(clean, corners, size), look)
    return _with_noise(lit.filter(ImageFilter.GaussianBlur(look.blur)), look)


def paper_light(photo: Image.Image) -> int:
    """How light the paper is, 0 to 255: most of the photo is darker than this."""
    counts = photo.convert("L").histogram()
    wanted, seen = PAPER_SHARE * sum(counts), 0
    for light, count in enumerate(counts):
        seen += count
        if seen >= wanted:
            return light
    return 0
