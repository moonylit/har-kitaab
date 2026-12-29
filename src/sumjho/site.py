"""Build the phone-ready website from the pages we may share."""

import html
import json
import shutil
from dataclasses import dataclass, replace
from pathlib import Path

from PIL import Image, ImageDraw

from sumjho import app_texts
from sumjho.audio import audio_name
from sumjho.document import Block, equations_in
from sumjho.languages import LANGUAGES
from sumjho.languages.base import Language
from sumjho.reader_page import reader_page, reading_texts, spoken_texts
from sumjho.translation import Translations

FILES = Path(__file__).with_name("site_files")
ICON_SIZES = (192, 512)
ICON_YELLOW = "#ffc400"
ICON_INK = "#17124a"
HEAD = """<link rel="manifest" href="../manifest.webmanifest">
<link rel="apple-touch-icon" href="../icon-192.png">
<meta name="theme-color" content="#ffc400">
<link rel="stylesheet" href="../site.css">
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
    SitePage("p4", "बीजगणित की दोहराई"),
    SitePage("p5", "त्रिकोणमिति और ज्यामिति की दोहराई"),
    SitePage("mr", "समीकरणांची उजळणी", language="mr"),
    SitePage("bn", "সমীকরণের পুনরালোচনা", language="bn"),
    SitePage("te", "సమీకరణాల పునశ్చరణ", language="te"),
    SitePage("ta", "சமன்பாடுகளின் மீள்பார்வை", language="ta"),
)


def _credit(page: SitePage) -> str:
    if page.source is None:
        text = LANGUAGES[page.language].page["our page"]
        return f'<footer><p data-ui="our page">{text}</p></footer>'
    return (
        f'<footer><p data-for="own">मूल पन्ना: <a href="{html.escape(page.source)}">TESS-India</a>, '
        "The Open University के नेतृत्व में और UK aid के सहयोग से। लाइसेंस: "
        '<a href="https://creativecommons.org/licenses/by-sa/3.0/">CC BY-SA 3.0</a>। '
        "हमने पन्ने को मशीन से पढ़कर सुनने लायक बनाया है। यह बदला हुआ पन्ना भी इसी "
        "लाइसेंस में है।</p>"
        f'<p data-for="english" hidden>Original page: <a href="{html.escape(page.source)}">'
        "TESS-India</a>, led by The Open University and funded by UK aid. Licence: "
        '<a href="https://creativecommons.org/licenses/by-sa/3.0/">CC BY-SA 3.0</a>. '
        "A machine read and changed this page so that it can be heard. The changed page has "
        "the same licence.</p></footer>"
    )


def _icon(size: int) -> Image.Image:
    """An equals sign, inside the middle part that phones never crop."""
    icon = Image.new("RGB", (size, size), ICON_YELLOW)
    draw = ImageDraw.Draw(icon)
    for top in (0.36, 0.54):
        box = [size * 0.27, size * top, size * 0.73, size * (top + 0.1)]
        draw.rounded_rectangle(box, radius=size * 0.03, fill=ICON_INK)
    return icon


def language_of(page: SitePage, translations: dict[str, Translations]) -> Language:
    known = translations.get(page.language, {})
    return replace(LANGUAGES[page.language], translations=known)


def _copy_audio(
    page: SitePage, blocks: list[Block], language: Language, audio: Path, folder: Path
) -> dict[str, str]:
    """Of each style, the equations or the whole page go along only if fully recorded."""
    names: dict[str, str] = {}
    for style in language.styles:
        for texts in (
            spoken_texts(blocks, style, language),
            reading_texts(page.title, [blocks], style, language),
        ):
            files = {t: audio_name(t, language.voice_code(t, style)) for t in texts}
            if all((audio / name).exists() for name in files.values()):
                names |= files
    (folder / "audio").mkdir(exist_ok=True)
    for name in names.values():
        shutil.copyfile(audio / name, folder / "audio" / name)
    return {text: f"../audio/{name}" for text, name in names.items()}


def _names(page: SitePage, translations: dict[str, Translations]) -> str:
    styles = translations.get(page.language, {}).items()
    names = {style: words[page.title] for style, words in styles if page.title in words}
    names[LANGUAGES[page.language].printed] = page.title
    return app_texts.own_name(page.title, names, page.language)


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
        "theme_color": ICON_YELLOW,
        "icons": icons,
    }
    return json.dumps(manifest, ensure_ascii=False, indent=2)


def _home(
    readings: dict[str, list[Block]],
    translations: dict[str, Translations],
    voice_at: str,
) -> str:
    """The Hindi pages first, then every other language under its own name."""
    groups = []
    for language in LANGUAGES.values():
        if all(page.language != language.code for page in SITE_PAGES):
            continue
        items = "\n".join(
            f'<li><a href="{page.name}/" {_names(page, translations)}>'
            f"{html.escape(page.title)}</a> "
            f"<span {app_texts.asks('equations count', count=count)}>"
            f"{app_texts.text('equations count', count=count)}</span></li>"
            for page in SITE_PAGES
            if page.language == language.code
            for count in [len(equations_in(readings[page.name]))]
        )
        groups.append(
            f'<section lang="{language.code}"><h3>{language.name}</h3>\n'
            f'<ul class="pages">\n{items}\n</ul></section>'
        )
    template = app_texts.with_texts((FILES / "home.html").read_text(encoding="utf-8"))
    return template.replace("{{pages}}", "\n".join(groups)).replace(
        "{{voiceAt}}", json.dumps(voice_at)
    )


def build_site(
    readings: dict[str, list[Block]],
    audio: Path,
    folder: Path,
    translations: dict[str, Translations] | None = None,
    voice_at: str = "",
) -> None:
    """readings has the blocks of exactly the pages in SITE_PAGES.

    translations has the words of the pages in their other styles, for each language.
    voice_at is only for the site on this computer, where a server can make a line.
    """
    names = {page.name for page in SITE_PAGES}
    if wrong := sorted(names ^ readings.keys()):
        raise ValueError(f"missing, or not allowed on the site: {', '.join(wrong)}")
    folder.mkdir(parents=True, exist_ok=True)
    for page in SITE_PAGES:
        blocks, language = readings[page.name], language_of(page, translations or {})
        link = f'<a href="../" data-ui="all pages">{language.page["all pages"]}</a>'
        voice = (
            "../question" if language.code == "hi" else f"../question/{language.code}"
        )
        text = reader_page(
            page.title,
            [blocks],
            _copy_audio(page, blocks, language, audio, folder),
            head=HEAD,
            top=f"<p>{link}</p>",
            foot=_credit(page),
            ask_at=voice,
            voice_at=voice_at,
            language=language,
        )
        (folder / page.name).mkdir(exist_ok=True)
        (folder / page.name / "index.html").write_text(text, encoding="utf-8")
    (folder / "index.html").write_text(
        _home(readings, translations or {}, voice_at), encoding="utf-8"
    )
    (folder / "manifest.webmanifest").write_text(_manifest(), encoding="utf-8")
    (folder / "language.js").write_text(app_texts.script(), encoding="utf-8")
    for name in ("app.js", "sw.js", "site.css", "scan.jpg", "chapters.css"):
        shutil.copyfile(FILES / name, folder / name)
    shutil.copytree(FILES / "fonts", folder / "fonts", dirs_exist_ok=True)
    for size in ICON_SIZES:
        _icon(size).save(folder / f"icon-{size}.png")
