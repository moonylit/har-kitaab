"""An accessible page of equations that can be explored part by part."""

import html
import json
import re
from pathlib import Path

from latex2mathml.converter import convert

from har_kitaab.document import Block, Cell, Equation, Line, equations_in
from har_kitaab.equation import (
    Above,
    Bars,
    Big,
    Choose,
    Frac,
    Group,
    Listing,
    Matrix,
    Mixed,
    Node,
    Num,
    Op,
    ParseError,
    Relation,
    Root,
    Row,
    Script,
    Suffix,
    Sym,
    is_value_and_condition,
    parse,
)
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
        },
    },
}


def _terms(items: tuple[Node, ...]) -> list[tuple[Node, ...]]:
    """Cut b² - 4ac into b² and -4ac: each sign stays with what follows it."""
    terms: list[tuple[Node, ...]] = []
    for item in items:
        starts_term = isinstance(item, Op) and not (
            terms and isinstance(terms[-1][-1], Op)
        )
        if starts_term or not terms:
            terms.append((item,))
        else:
            terms[-1] = (*terms[-1], item)
    return terms


def _row_parts(row: Row) -> list[tuple[str, Node]]:
    terms = _terms(row.items)
    if len(terms) > 1:
        return [("", t[0] if len(t) == 1 else Row(t)) for t in terms]
    things = [item for item in row.items if not isinstance(item, Op)]
    return parts(things[0]) if len(things) == 1 else [("", item) for item in things]


def _cells(row: tuple[Node, ...], kind: str) -> Node:
    if len(row) == 1:
        return row[0]
    if kind == "lines" and is_value_and_condition(row):
        return Listing(row, ("when",))
    return Row(row) if kind == "lines" else Listing(row, (",",) * (len(row) - 1))


def parts(node: Node) -> list[tuple[str, Node]]:
    """The parts one step inside a node, each with its place, a key of Wording.places."""
    match node:
        case Row():
            return _row_parts(node)
        case Relation((left, right), _):
            return [("left", left), ("right", right)]
        case Relation(sides, _):
            return [(f"side {n}", side) for n, side in enumerate(sides, 1)]
        case Frac(top, bottom):
            return [("top", top), ("bottom", bottom)]
        case Root(body, None):
            return [("in root", body)]
        case Root(body, index):
            return [("index", index), ("in root", body)]
        case Group(_, body):
            return [("in bracket", body)]
        case Bars(body) | Above(_, body) | Suffix(body, _):
            is_letter = isinstance(body, Num | Sym)
            return [] if is_letter else [("inside", body)]
        case Listing(items, _):
            return [("", item) for item in items]
        case Mixed(whole, Frac(top, bottom)):
            return [("", whole), ("top", top), ("bottom", bottom)]
        case Choose(_, top, bottom):
            return [("upper number", top), ("lower number", bottom)]
        case Big(_, low, high):
            named = [("lower", low), ("upper", high)]
            return [(name, part) for name, part in named if part is not None]
        case Matrix(kind, rows):
            place = "line" if kind == "lines" else "row"
            return [
                (f"{place} {n}", _cells(row, kind)) for n, row in enumerate(rows, 1)
            ]
        case Script(sup=Sym("circ"), sub=None):
            return []
        case Script(Group(opening="[") as body, sub, sup) if sub and sup:
            return [("inside", body), ("lower", sub), ("upper", sup)]
        case Script(base, sub, sup):
            named = [("base", base), ("sub", sub), ("power", sup)]
            return [(name, part) for name, part in named if part is not None]
    return []


def _place_name(place: str, style: str) -> str:
    """Sides are numbered when there are more than two, as in side 3."""
    name, _, number = place.partition(" ")
    places = WORDINGS[style].places
    if number.isdecimal():
        return f"{places[name]} {speak(Num(number), style)}"
    return places[place]


def _part_tree(place: str, node: Node, whole: Node, style: str) -> dict:
    said = speak(node, style, whole)
    return {
        "place": place.partition(" ")[0] if place[-1:].isdecimal() else place,
        "text": f"{_place_name(place, style)}: {said}" if place else said,
        "parts": [_part_tree(name, part, whole, style) for name, part in parts(node)],
    }


def equation_tree(latex: str, style: str) -> dict:
    """What is said for the equation and for every part inside it."""
    try:
        whole = parse(latex)
    except ParseError:
        return {"place": "", "text": UNREADABLE, "parts": []}
    return _part_tree("", whole, whole, style)


def _tree_texts(tree: dict) -> list[str]:
    inner = [text for part in tree["parts"] for text in _tree_texts(part)]
    return [tree["text"], *inner]


def spoken_texts(blocks: list[Block], style: str) -> list[str]:
    """Every line the equations on a page can say in one style, each once."""
    trees = [equation_tree(latex, style) for latex in equations_in(blocks)]
    said = [text for tree in trees for text in _tree_texts(tree)]
    return list(dict.fromkeys([*said, *MESSAGES.values()]))


def _script_json(value: dict | str) -> str:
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
        .replace("{{audio}}", _script_json(audio or {}))
        .replace("{{body}}", _book_html(pages))
    )
