"""An accessible page of equations that can be explored part by part."""

import html
import json
from pathlib import Path

from latex2mathml.converter import convert

from har_kitaab.equation import (
    Frac,
    Group,
    Node,
    Op,
    ParseError,
    Relation,
    Root,
    Row,
    Script,
    Sym,
    parse,
)
from har_kitaab.speech import speak

TEMPLATE = Path(__file__).with_name("reader_page.html")
UNREADABLE = "यह समीकरण पढ़ा नहीं जा सका"
MESSAGES = {
    "nothingInside": "इसके अंदर और कुछ नहीं है",
    "atWhole": "आप पूरे समीकरण पर हैं",
    "lastEquation": "यह आख़िरी समीकरण है",
    "firstEquation": "यह पहला समीकरण है",
    "lastPart": "यह आख़िरी हिस्सा है",
    "firstPart": "यह पहला हिस्सा है",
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


def parts(node: Node) -> list[tuple[str, Node]]:
    """The parts one step inside a node, each with the name of its place."""
    match node:
        case Row():
            return _row_parts(node)
        case Relation((left, right), _):
            return [("बायाँ पक्ष", left), ("दायाँ पक्ष", right)]
        case Relation(sides, _):
            return [(f"पक्ष {n}", side) for n, side in enumerate(sides, 1)]
        case Frac(top, bottom):
            return [("ऊपर", top), ("नीचे", bottom)]
        case Root(body, None):
            return [("मूल के अंदर", body)]
        case Root(body, index):
            return [("मूल का घातांक", index), ("मूल के अंदर", body)]
        case Group(_, body):
            return [("कोष्ठक के अंदर", body)]
        case Script(sup=Sym("circ"), sub=None):
            return []
        case Script(base, sub, sup):
            named = [("आधार", base), ("पादांक", sub), ("घात", sup)]
            return [(name, part) for name, part in named if part is not None]
    return []


def _part_tree(place: str, node: Node, whole: Node) -> dict:
    said = speak(node, whole)
    return {
        "text": f"{place}: {said}" if place else said,
        "parts": [_part_tree(name, part, whole) for name, part in parts(node)],
    }


def equation_tree(latex: str) -> dict:
    """What is said for the equation and for every part inside it."""
    try:
        whole = parse(latex)
    except ParseError:
        return {"text": UNREADABLE, "parts": []}
    return _part_tree("", whole, whole)


def _tree_texts(tree: dict) -> list[str]:
    inner = [text for part in tree["parts"] for text in _tree_texts(part)]
    return [tree["text"], *inner]


def spoken_texts(equations: list[str]) -> list[str]:
    """Every line a page with these equations can say, each once."""
    said = [text for latex in equations for text in _tree_texts(equation_tree(latex))]
    return list(dict.fromkeys([*said, *MESSAGES.values()]))


def _script_json(value: dict) -> str:
    return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c")


def _equation_item(latex: str) -> str:
    tree = equation_tree(latex)
    data = html.escape(json.dumps(tree, ensure_ascii=False))
    picture = (
        f"<code>{html.escape(latex)}</code>"
        if tree["text"] == UNREADABLE
        else convert(latex)
    )
    return (
        '<li><div class="equation" tabindex="0" role="application" '
        f'aria-roledescription="समीकरण" aria-label="{html.escape(tree["text"])}" '
        f'data-parts="{data}"><div aria-hidden="true">{picture}</div></div></li>'
    )


def reader_page(
    title: str, equations: list[str], audio: dict[str, str] | None = None
) -> str:
    """audio maps a spoken line to its sound file; other lines stay with the reader."""
    items = "\n".join(_equation_item(latex) for latex in equations)
    template = TEMPLATE.read_text(encoding="utf-8")
    return (
        template.replace("{{title}}", html.escape(title))
        .replace("{{messages}}", _script_json(MESSAGES))
        .replace("{{audio}}", _script_json(audio or {}))
        .replace("{{equations}}", items)
    )
