"""Sumjho's name, icon and colours, in one place for every page.

The letters of the name are outlines of Anek Devanagari 800 (SIL Open Font License, see
site_files/fonts/OFL.txt). The dot of the j is a plus sign and the o is a play button.
"""

from pathlib import Path

from PIL import Image, ImageDraw

VIOLET, LIME, LAVENDER = "#5b34b5", "#d2f24b", "#f0e9ff"
LOOK = Path(__file__).with_name("site_files") / "look.css"
LETTERS = (
    (
        "M516 29Q428 29 350 18Q272 7 207 -10Q142 -28 92 -47L61 -375Q141 -341 250 -310"
        "Q359 -280 479 -280Q586 -280 628 -302Q671 -324 671 -373V-377Q671 -410 650 -432"
        "Q630 -453 582 -472Q534 -492 453 -518Q322 -560 232 -610Q142 -659 96 -734Q50 -808"
        " 50 -924V-939Q50 -1118 174 -1212Q297 -1307 534 -1307Q673 -1307 774 -1284Q876"
        " -1261 950 -1228L981 -922Q901 -958 803 -982Q705 -1005 597 -1005Q526 -1005 486"
        " -996Q447 -986 432 -968Q417 -949 417 -922V-919Q417 -891 436 -870Q454 -848 503"
        " -826Q552 -804 643 -775Q773 -734 862 -689Q950 -644 995 -574Q1040 -503 1040 -383"
        "V-369Q1040 -170 911 -70Q782 29 516 29Z"
    ),
    (
        "M1164 -985H1518V-419Q1518 -372 1530 -338Q1541 -304 1569 -286Q1597 -268 1645"
        " -268Q1683 -268 1712 -281Q1740 -294 1760 -316Q1781 -338 1793 -364L1847 -218"
        "H1790Q1775 -150 1740 -95Q1704 -40 1641 -8Q1578 24 1478 24Q1371 24 1301 -18Q1231"
        " -60 1198 -144Q1164 -229 1164 -358ZM1789 -985H2143V0H1791L1802 -253L1789 -289Z"
    ),
    (
        "M3867 0H3513V-576Q3513 -620 3502 -652Q3492 -683 3467 -700Q3442 -717 3398 -717"
        "Q3363 -717 3336 -704Q3310 -691 3292 -670Q3273 -648 3263 -621L3232 -767H3262"
        "Q3277 -836 3311 -890Q3345 -945 3406 -977Q3468 -1009 3565 -1009Q3669 -1009 3736"
        " -968Q3802 -927 3834 -844Q3867 -762 3867 -637ZM2667 0H2313V-985H2665L2654 -705"
        "L2667 -696ZM3267 0H2913V-576Q2913 -620 2902 -652Q2892 -683 2867 -700Q2842 -717"
        " 2798 -717Q2763 -717 2736 -704Q2710 -691 2692 -670Q2673 -648 2663 -621L2609"
        " -767H2666Q2681 -836 2714 -890Q2748 -945 2809 -977Q2870 -1009 2965 -1009Q3102"
        " -1009 3172 -938Q3241 -867 3258 -733Q3260 -713 3264 -682Q3267 -651 3267 -628Z"
    ),
    (
        "M4397 -162H4043V-985H4397ZM4034 362Q3989 362 3950 358Q3911 353 3882 345L3857 66"
        "Q3875 71 3894 74Q3912 77 3931 77Q4000 77 4022 41Q4043 5 4043 -56V-206H4397V-31"
        "Q4397 87 4362 175Q4328 263 4249 312Q4170 362 4034 362Z"
    ),
    (
        "M5545 0H5191V-566Q5191 -613 5180 -647Q5168 -681 5140 -699Q5113 -717 5064 -717"
        "Q5027 -717 4998 -704Q4969 -691 4949 -670Q4929 -648 4917 -621L4845 -767H4925"
        "Q4940 -836 4974 -890Q5009 -945 5072 -977Q5134 -1009 5231 -1009Q5339 -1009 5408"
        " -967Q5478 -925 5512 -840Q5545 -756 5545 -627ZM4920 0H4566V-1319H4918V-1033"
        "L4913 -691L4920 -663Z"
    ),
)
PLUS = "M4145-1540h150v175h175v150h-175v175h-150v-175h-175v-150h175z"
PLAY = "M6040-762L6474-495L6040-228Z"
LOGO = (
    '<svg class="logo" viewBox="50 -1560 6675 1930" role="img" aria-label="Sumjho">'
    f'<path class="word" d="{"".join(LETTERS)}"/><path class="sign" d="{PLUS}"/>'
    '<circle class="sign" cx="6190" cy="-495" r="535"/>'
    f'<path class="play" d="{PLAY}"/></svg>'
)
FINER = 4


def dressed(template: str) -> str:
    """Puts the look and the logo where a page asks for them."""
    look = LOOK.read_text(encoding="utf-8")
    return template.replace("{{look}}", look).replace("{{logo}}", LOGO)


def icon(size: int, scale: float = 0.74) -> Image.Image:
    """The play button of the name with its plus. A smaller scale leaves more room."""
    big = size * FINER
    picture = Image.new("RGB", (big, big), VIOLET)
    draw = ImageDraw.Draw(picture)

    def at(*points: tuple[float, float]) -> list[tuple[float, float]]:
        # Drawn on a square of 1000, around the middle of the play button and its plus.
        return [
            tuple((0.5 + (side - 500) / 1000 * scale) * big for side in point)
            for point in points
        ]

    draw.ellipse(at((70, 200), (840, 970)), fill=LIME)
    draw.polygon(at((347, 392), (659, 585), (347, 778)), fill=VIOLET)
    draw.rectangle(at((812, 20), (907, 319)), fill=LIME)
    draw.rectangle(at((710, 122), (1009, 217)), fill=LIME)
    return picture.resize((size, size), Image.Resampling.LANCZOS)
