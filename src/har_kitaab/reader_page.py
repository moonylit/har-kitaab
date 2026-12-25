"""An accessible page of equations that can be explored part by part."""

import html
import json
import re
from itertools import pairwise
from pathlib import Path

from latex2mathml.converter import convert

from har_kitaab.changes import what_changed
from har_kitaab.document import Block, Cell, Equation, Line, equations_in
from har_kitaab.equation import Node, ParseError, Relation, Sym, parse
from har_kitaab.parts import parts, place_name
from har_kitaab.speech import speak
from har_kitaab.wording import WORDINGS

TEMPLATE = Path(__file__).with_name("reader_page.html")
QUESTIONS = Path(__file__).with_name("questions.js")
MICROPHONE = Path(__file__).with_name("microphone.js")
DEFAULT_STYLE = next(iter(WORDINGS))
UNREADABLE = "यह समीकरण पढ़ा नहीं जा सका"
EMPTY_PAGE = "इस पन्ने पर कुछ पढ़ा नहीं जा सका।"
MACHINE_DESCRIPTION = "यहाँ एक चित्र है। आगे का वर्णन मशीन ने लिखा है और ग़लत हो सकता है:"
IMAGE = "यहाँ एक चित्र है, जिसका वर्णन नहीं है।"
MESSAGES = {
    "nothingInside": "इसके अंदर और कुछ नहीं है",
    "atWhole": "आप पूरे समीकरण पर हैं",
    "lastEquation": "यह आख़िरी समीकरण है",
    "firstEquation": "यह पहला समीकरण है",
    "lastPart": "यह आख़िरी हिस्सा है",
    "firstPart": "यह पहला हिस्सा है",
}


# Not in MESSAGES, because these lines are never recorded.
ASKING = {
    "unreadable": UNREADABLE,
    "notUnderstood": "समझ नहीं आया। आप पूछ सकते हैं:",
    "noSuchPart": "इस समीकरण में {name} नहीं है।",
    "noSuchPlace": "ऐसा हिस्सा इस समीकरण में नहीं है।",
    "fewer": "इस समीकरण में {name} सिर्फ़ {count} है।",
    "found": "{count} हिस्से मिले।",
    "pickOne": "नंबर बताइए।",
    "noSlowVoice": "यहाँ धीमी आवाज़ नहीं है। स्क्रीन रीडर की रफ़्तार कम करके सुनें।",
    "voiceNote": "माइक सिर्फ़ यह बटन दबाने पर चालू होता है। बीप के बाद बोलें, फिर बटन "
    "दोबारा दबाएँ। आपकी आवाज़ का यह छोटा टुकड़ा शब्द पहचानने के लिए Sarvam कंपनी को जाता "
    "है। हम उसे सहेजते नहीं।",
    "voiceOff": "बोलकर सवाल पूछना यहाँ बंद है। नीचे लिखकर पूछें।",
    "startTalking": "बोलकर पूछें",
    "doneTalking": "बोल लिया, भेजें",
    "wait": "रुकिए, सवाल पहचाना जा रहा है।",
    "heard": "सुना गया:",
    "previousUnreadable": "पिछला समीकरण पढ़ा नहीं जा सका, इसलिए बदलाव नहीं बता सकते।",
    "nothingHeard": "कुछ सुनाई नहीं दिया। बीप के बाद बोलें।",
    "notSent": "सवाल पहचाना नहीं जा सका। फिर कोशिश करें या लिखकर पूछें।",
    "noMicrophone": "माइक नहीं खुला। ब्राउज़र में इजाज़त दें या लिखकर पूछें।",
    "names": {
        "hinglish": {
            "again": "फिर से",
            "slow": "धीरे",
            "numerator": "numerator",
            "denominator": "denominator",
            "above": "ऊपर का हिस्सा",
            "below": "नीचे का हिस्सा",
            "root": "root",
            "power": "power",
            "left": "left side",
            "right": "right side",
            "next": "अगला",
            "back": "पिछला",
            "change": "क्या बदला",
        },
        "hindi": {
            "again": "फिर से",
            "slow": "धीरे",
            "numerator": "अंश",
            "denominator": "हर",
            "above": "ऊपर का हिस्सा",
            "below": "नीचे का हिस्सा",
            "root": "मूल",
            "power": "घात",
            "left": "बायाँ पक्ष",
            "right": "दायाँ पक्ष",
            "next": "अगला",
            "back": "पिछला",
            "change": "क्या बदला",
        },
        "english": {
            "again": "again",
            "slow": "slower",
            "numerator": "numerator",
            "denominator": "denominator",
            "above": "top",
            "below": "bottom",
            "root": "root",
            "power": "power",
            "left": "left side",
            "right": "right side",
            "next": "next",
            "back": "back",
            "change": "what changed",
        },
    },
}


def _part_tree(place: str, node: Node, whole: Node, style: str) -> dict:
    said = speak(node, style, whole)
    # Lets "x ki power" find the power of x.
    letter = {"letter": node.name.lower()} if isinstance(node, Sym) else {}
    return letter | {
        "place": place.partition(" ")[0] if place[-1:].isdecimal() else place,
        "text": f"{place_name(place, style)}: {said}" if place else said,
        "parts": [_part_tree(name, part, whole, style) for name, part in parts(node)],
    }


def equation_tree(latex: str, style: str) -> dict:
    """What is said for the equation and for every part inside it."""
    whole = _tree_or_none(latex)
    if whole is None:
        return {"place": "", "text": UNREADABLE, "parts": []}
    return _with_changes(_part_tree("", whole, whole, style), whole, style)


def _with_changes(tree: dict, whole: Node, style: str) -> dict:
    """In a = b = c each side after the first one also says what changed in it."""
    if not isinstance(whole, Relation) or len(whole.sides) < 3:
        return tree
    changes = [
        {"change": what_changed(before, after, style)}
        for before, after in pairwise(whole.sides)
    ]
    first, *rest = tree["parts"]
    later = [part | change for part, change in zip(rest, changes, strict=True)]
    return tree | {"parts": [first, *later]}


def changes_from_previous(equations: list[str]) -> list[dict[str, str]]:
    """What changed since the equation before, for each one after the first."""
    trees = [_tree_or_none(latex) for latex in equations]
    return [
        {style: _change(before, after, style) for style in WORDINGS}
        for before, after in pairwise(trees)
    ]


def _tree_or_none(latex: str) -> Node | None:
    try:
        return parse(latex)
    except ParseError:
        return None


def _change(before: Node | None, after: Node | None, style: str) -> str:
    if after is None:
        return UNREADABLE
    if before is None:
        return ASKING["previousUnreadable"]
    return what_changed(before, after, style)


def _tree_texts(tree: dict) -> list[str]:
    inner = [text for part in tree["parts"] for text in _tree_texts(part)]
    return [tree["text"], *inner]


def spoken_texts(blocks: list[Block], style: str) -> list[str]:
    """Every line the equations on a page can say in one style, each once."""
    trees = [equation_tree(latex, style) for latex in equations_in(blocks)]
    said = [text for tree in trees for text in _tree_texts(tree)]
    return list(dict.fromkeys([*said, *MESSAGES.values()]))


def _script_json(value: dict | list | str) -> str:
    return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c")


def _equation_html(latex: str) -> str:
    trees = {style: equation_tree(latex, style) for style in WORDINGS}
    text = trees[DEFAULT_STYLE]["text"]
    data = html.escape(json.dumps(trees, ensure_ascii=False))
    picture = (
        f"<code>{html.escape(latex)}</code>" if text == UNREADABLE else convert(latex)
    )
    return (
        '<span class="equation" tabindex="0" role="application" '
        f'aria-roledescription="समीकरण" aria-label="{html.escape(text)}" '
        f'data-parts="{data}"><span aria-hidden="true">{picture}</span></span>'
    )


def _line_html(line: Line) -> str:
    return "".join(
        _equation_html(part.latex)
        if isinstance(part, Equation)
        else html.escape(part.text)
        for part in line
    )


def _image_html(block: Block) -> str:
    if not block.lines:
        return f"<p>{IMAGE}</p>"
    text = _line_html(block.lines[0])
    # Marked as English, so a screen reader does not say it in its Hindi voice.
    language = "" if re.search(r"[\u0900-\u097f]", text) else ' lang="en"'
    return f"<p>{MACHINE_DESCRIPTION} <span{language}>{text}</span></p>"


def _cell_html(cell: Cell) -> str:
    """A screen reader says the names of the row and column with each cell."""
    tag = "th" if cell.head else "td"
    is_wide = cell.head == "col" and cell.columns > 1
    is_tall = cell.head == "row" and cell.rows > 1
    scope = f"{cell.head}group" if is_wide or is_tall else cell.head
    named = f' scope="{scope}"' if scope else ""
    columns = f' colspan="{cell.columns}"' if cell.columns > 1 else ""
    rows = f' rowspan="{cell.rows}"' if cell.rows > 1 else ""
    return f"<{tag}{named}{columns}{rows}>{_line_html(cell.line)}</{tag}>"


def _block_html(block: Block, heading: str) -> str:
    lines = [_line_html(line) for line in block.lines]
    match block.kind:
        case "heading":
            return "".join(f"<{heading}>{line}</{heading}>" for line in lines)
        case "list":
            return "<ul>" + "".join(f"<li>{line}</li>" for line in lines) + "</ul>"
        case "table":
            rows = "".join(
                f"<tr>{''.join(map(_cell_html, row))}</tr>" for row in block.rows
            )
            return f'<div class="table"><table>{rows}</table></div>'
        case "image":
            return _image_html(block)
    return "".join(f"<p>{line}</p>" for line in lines)


def _page_html(blocks: list[Block], heading: str) -> str:
    if not blocks:
        return f"<p>{EMPTY_PAGE}</p>"
    return "\n".join(_block_html(block, heading) for block in blocks)


def _book_html(pages: list[list[Block]]) -> str:
    """A single page needs no page headings and no list of pages."""
    if len(pages) == 1:
        return f'<article aria-label="पन्ना">\n{_page_html(pages[0], "h2")}\n</article>'
    numbered = list(enumerate(pages, 1))
    links = "".join(f'<li><a href="#p{n}">पन्ना {n}</a></li>' for n, _ in numbered)
    articles = [
        f'<article aria-labelledby="p{n}">\n<h2 id="p{n}" tabindex="-1">पन्ना {n}</h2>\n'
        f"{_page_html(blocks, 'h3')}\n</article>"
        for n, blocks in numbered
    ]
    return "\n".join([f'<nav aria-label="पन्ने"><ul>{links}</ul></nav>', *articles])


def reader_page(
    title: str,
    pages: list[list[Block]],
    audio: dict[str, str] | None = None,
    head: str = "",
    top: str = "",
    foot: str = "",
    ask_at: str = "",
) -> str:
    """audio maps a spoken line to its sound file; other lines stay with the reader.

    head, top and foot are ready HTML that a website adds around the page. ask_at is the
    address for spoken questions; without it questions can only be typed.
    """
    template = TEMPLATE.read_text(encoding="utf-8")
    equations = equations_in([block for blocks in pages for block in blocks])
    return (
        template.replace("{{title}}", html.escape(title))
        .replace("{{head}}", head)
        .replace("{{top}}", top)
        .replace("{{foot}}", foot)
        .replace("{{questions}}", QUESTIONS.read_text(encoding="utf-8"))
        .replace("{{microphone}}", MICROPHONE.read_text(encoding="utf-8"))
        .replace("{{askAt}}", _script_json(ask_at))
        .replace("{{messages}}", _script_json(MESSAGES))
        .replace("{{asking}}", _script_json(ASKING))
        .replace("{{changes}}", _script_json(changes_from_previous(equations)))
        .replace("{{audio}}", _script_json(audio or {}))
        .replace("{{body}}", _book_html(pages))
    )
