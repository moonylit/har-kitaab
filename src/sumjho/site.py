"""Build the phone-ready website from the pages we may share."""

import html
import json
import shutil
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw

from sumjho.audio import missing_texts, saved_audio
from sumjho.document import Block, equations_in
from sumjho.languages import LANGUAGES
from sumjho.reader_page import reader_page, reading_texts, spoken_texts

FILES = Path(__file__).with_name("site_files")
ICON_SIZES = (192, 512)
ICON_BLUE = "#0b3d91"
HEAD = """<link rel="manifest" href="../manifest.webmanifest">
<link rel="apple-touch-icon" href="../icon-192.png">
<meta name="theme-color" content="#0b3d91">
<script src="../app.js" defer></script>"""


@dataclass(frozen=True)
class SitePage:
    name: str
    title: str
    source: str | None = None
    language: str = "hi"


TESS_INDIA = "https://www.open.edu/openlearncreate/mod/resource/view.php?id="
SITE_PAGES = (
    SitePage("p1", "समीकरण हल करने के नियम", f"{TESS_INDIA}76264"),
    SitePage("p2", "समीकरण बनाना और उसकी कहानी सोचना", f"{TESS_INDIA}76264"),
    SitePage("p3", "बीजगणितीय सर्वसमिकाएँ", f"{TESS_INDIA}76643"),
    SitePage("p4", "द्विघात समीकरण और बीजगणित की दोहराई"),
    SitePage("p5", "त्रिकोणमिति और ज्यामिति की दोहराई"),
    SitePage("mr", "समीकरणांची उजळणी", language="mr"),
    SitePage("bn", "সমীকরণের পুনরালোচনা", language="bn"),
    SitePage("te", "సమీకరణాల పునశ్చరణ", language="te"),
    SitePage("ta", "சமன்பாடுகளின் மீள்பார்வை", language="ta"),
)


def _credit(page: SitePage) -> str:
    if page.source is None:
        text = LANGUAGES[page.language].page["our page"]
        return f"<footer><p>{text}</p></footer>"
    return (
        f'<footer><p>मूल पन्ना: <a href="{html.escape(page.source)}">TESS-India</a>, '
        "The Open University के नेतृत्व में और UK aid के सहयोग से। लाइसेंस: "
        '<a href="https://creativecommons.org/licenses/by-sa/3.0/">CC BY-SA 3.0</a>। '
        "हमने पन्ने को मशीन से पढ़कर सुनने लायक बनाया है। यह बदला हुआ पन्ना भी इसी "
        "लाइसेंस में है।</p></footer>"
    )


def _icon(size: int) -> Image.Image:
    """An equals sign, inside the middle part that phones never crop."""
    icon = Image.new("RGB", (size, size), ICON_BLUE)
    draw = ImageDraw.Draw(icon)
    for top in (0.36, 0.54):
        box = [size * 0.27, size * top, size * 0.73, size * (top + 0.1)]
        draw.rounded_rectangle(box, radius=size * 0.03, fill="white")
    return icon


def _copy_audio(
    page: SitePage, blocks: list[Block], audio: Path, folder: Path
) -> dict[str, str]:
    """Of each style, the equations or the whole page go along only if fully recorded."""
    language = LANGUAGES[page.language]
    lines = [
        texts
        for style in language.styles
        for texts in (
            spoken_texts(blocks, style, language),
            reading_texts(page.title, [blocks], style, language),
        )
    ]
    code = language.sarvam_code
    recorded = [
        t for texts in lines if not missing_texts(texts, audio, code) for t in texts
    ]
    if not recorded:
        return {}
    links = saved_audio(recorded, audio, code)
    (folder / "audio").mkdir(exist_ok=True)
    names = {text: Path(link).name for text, link in links.items()}
    for name in names.values():
        shutil.copyfile(audio / name, folder / "audio" / name)
    return {text: f"../audio/{name}" for text, name in names.items()}


def _manifest() -> str:
    icons = [
        {
            "src": f"icon-{size}.png",
            "sizes": f"{size}x{size}",
            "type": "image/png",
            "purpose": "any maskable",
        }
        for size in ICON_SIZES
    ]
    manifest = {
        "name": "Sumjho",
        "short_name": "Sumjho",
        "lang": "hi",
        "start_url": "./",
        "scope": "./",
        "display": "standalone",
        "background_color": "#ffffff",
        "theme_color": ICON_BLUE,
        "icons": icons,
    }
    return json.dumps(manifest, ensure_ascii=False, indent=2)


def _home(readings: dict[str, list[Block]]) -> str:
    """The Hindi pages first, then every other language under its own name."""
    groups = []
    for language in LANGUAGES.values():
        items = "\n".join(
            f'<li><a href="{page.name}/">{html.escape(page.title)}</a> '
            f"<span>{len(equations_in(readings[page.name]))} "
            f"{language.page['equation']}</span></li>"
            for page in SITE_PAGES
            if page.language == language.code
        )
        groups.append(
            f'<section lang="{language.code}"><h3>{language.name}</h3>\n'
            f'<ul class="pages">\n{items}\n</ul></section>'
        )
    template = (FILES / "home.html").read_text(encoding="utf-8")
    return template.replace("{{pages}}", "\n".join(groups))


def build_site(readings: dict[str, list[Block]], audio: Path, folder: Path) -> None:
    """readings has the blocks of exactly the pages in SITE_PAGES."""
    names = {page.name for page in SITE_PAGES}
    if wrong := sorted(names ^ readings.keys()):
        raise ValueError(f"missing, or not allowed on the site: {', '.join(wrong)}")
    folder.mkdir(parents=True, exist_ok=True)
    for page in SITE_PAGES:
        blocks, language = readings[page.name], LANGUAGES[page.language]
        home = f'<p><a href="../">{language.page["all pages"]}</a></p>'
        voice = (
            "../question" if language.code == "hi" else f"../question/{language.code}"
        )
        text = reader_page(
            page.title,
            [blocks],
            _copy_audio(page, blocks, audio, folder),
            head=HEAD,
            top=home,
            foot=_credit(page),
            ask_at=voice,
            language=language,
        )
        (folder / page.name).mkdir(exist_ok=True)
        (folder / page.name / "index.html").write_text(text, encoding="utf-8")
    (folder / "index.html").write_text(_home(readings), encoding="utf-8")
    (folder / "manifest.webmanifest").write_text(_manifest(), encoding="utf-8")
    for name in ("app.js", "sw.js"):
        shutil.copyfile(FILES / name, folder / name)
    for size in ICON_SIZES:
        _icon(size).save(folder / f"icon-{size}.png")
