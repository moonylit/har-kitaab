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
from har_kitaab.languages import LANGUAGES, WORDINGS
from har_kitaab.languages.base import Language
from har_kitaab.parts import parts, place_name
from har_kitaab.speech import speak

TEMPLATE = Path(__file__).with_name("reader_page.html")
QUESTIONS = Path(__file__).with_name("questions.js")
MICROPHONE = Path(__file__).with_name("microphone.js")
HINDI_PAGE = LANGUAGES["hi"]
# Letters whose power can be asked for by name.
ASKED_LETTERS = (*"xyznmabcdpqr", "theta", "alpha", "beta")


def _part_tree(place: str, node: Node, whole: Node, style: str) -> dict:
    said = speak(node, style, whole)
    # Lets "x ki power" find the power of x.
    letter = {"letter": node.name.lower()} if isinstance(node, Sym) else {}
    return letter | {
        "place": place.partition(" ")[0] if place[-1:].isdecimal() else place,
        "text": f"{place_name(place, style)}: {said}" if place else said,
        "parts": [_part_tree(name, part, whole, style) for name, part in parts(node)],
    }


def equation_tree(latex: str, style: str, language: Language = HINDI_PAGE) -> dict:
    """What is said for the equation and for every part inside it."""
    whole = _tree_or_none(latex)
    if whole is None:
        return {"place": "", "text": language.asking["unreadable"], "parts": []}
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


def changes_from_previous(
    equations: list[str], language: Language
) -> list[dict[str, str]]:
    """What changed since the equation before, for each one after the first."""
    trees = [_tree_or_none(latex) for latex in equations]
    return [
        {style: _change(before, after, style, language) for style in language.styles}
        for before, after in pairwise(trees)
    ]


def _tree_or_none(latex: str) -> Node | None:
    try:
        return parse(latex)
    except ParseError:
        return None


def _change(
    before: Node | None, after: Node | None, style: str, language: Language
) -> str:
    if after is None:
        return language.asking["unreadable"]
    if before is None:
        return language.asking["previousUnreadable"]
    return what_changed(before, after, style)


def _tree_texts(tree: dict) -> list[str]:
    inner = [text for part in tree["parts"] for text in _tree_texts(part)]
    return [tree["text"], *inner]


def spoken_texts(
    blocks: list[Block], style: str, language: Language = HINDI_PAGE
) -> list[str]:
    """Every line the equations on a page can say in one style, each once."""
    trees = [equation_tree(latex, style, language) for latex in equations_in(blocks)]
    said = [text for tree in trees for text in _tree_texts(tree)]
    return list(dict.fromkeys([*said, *language.messages.values()]))


def _script_json(value: dict | list | str) -> str:
    return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c")


def _equation_html(latex: str, language: Language) -> str:
    trees = {style: equation_tree(latex, style, language) for style in language.styles}
    text = next(iter(trees.values()))["text"]
    data = html.escape(json.dumps(trees, ensure_ascii=False))
    is_readable = text != language.asking["unreadable"]
    picture = convert(latex) if is_readable else f"<code>{html.escape(latex)}</code>"
    return (
        '<span class="equation" tabindex="0" role="application" '
        f'aria-roledescription="{language.page["equation"]}" '
        f'aria-label="{html.escape(text)}" '
        f'data-parts="{data}"><span aria-hidden="true">{picture}</span></span>'
    )


def _line_html(line: Line, language: Language) -> str:
    return "".join(
        _equation_html(part.latex, language)
        if isinstance(part, Equation)
        else html.escape(part.text)
        for part in line
    )


def _image_html(block: Block, language: Language) -> str:
    if not block.lines:
        return f"<p>{language.page['image']}</p>"
    text = _line_html(block.lines[0], language)
    # Marked as English, so a screen reader does not say it in the voice of the page.
    english = "" if re.search(r"[\u0900-\u0d7f]", text) else ' lang="en"'
    warning = language.page["machine description"]
    return f"<p>{warning} <span{english}>{text}</span></p>"


def _cell_html(cell: Cell, language: Language) -> str:
    """A screen reader says the names of the row and column with each cell."""
    tag = "th" if cell.head else "td"
    is_wide = cell.head == "col" and cell.columns > 1
    is_tall = cell.head == "row" and cell.rows > 1
    scope = f"{cell.head}group" if is_wide or is_tall else cell.head
    named = f' scope="{scope}"' if scope else ""
    columns = f' colspan="{cell.columns}"' if cell.columns > 1 else ""
    rows = f' rowspan="{cell.rows}"' if cell.rows > 1 else ""
    return f"<{tag}{named}{columns}{rows}>{_line_html(cell.line, language)}</{tag}>"


def _block_html(block: Block, heading: str, language: Language) -> str:
    lines = [_line_html(line, language) for line in block.lines]
    match block.kind:
        case "heading":
            return "".join(f"<{heading}>{line}</{heading}>" for line in lines)
        case "list":
            return "<ul>" + "".join(f"<li>{line}</li>" for line in lines) + "</ul>"
        case "table":
            rows = "".join(
                f"<tr>{''.join(_cell_html(cell, language) for cell in row)}</tr>"
                for row in block.rows
            )
            return f'<div class="table"><table>{rows}</table></div>'
        case "image":
            return _image_html(block, language)
    return "".join(f"<p>{line}</p>" for line in lines)


def _page_html(blocks: list[Block], heading: str, language: Language) -> str:
    if not blocks:
        return f"<p>{language.page['empty page']}</p>"
    return "\n".join(_block_html(block, heading, language) for block in blocks)


def _book_html(pages: list[list[Block]], language: Language) -> str:
    """A single page needs no page headings and no list of pages."""
    name = language.page["page"]
    if len(pages) == 1:
        body = _page_html(pages[0], "h2", language)
        return f'<article aria-label="{name}">\n{body}\n</article>'
    numbered = list(enumerate(pages, 1))
    links = "".join(f'<li><a href="#p{n}">{name} {n}</a></li>' for n, _ in numbered)
    articles = [
        f'<article aria-labelledby="p{n}">\n<h2 id="p{n}" tabindex="-1">{name} {n}</h2>\n'
        f"{_page_html(blocks, 'h3', language)}\n</article>"
        for n, blocks in numbered
    ]
    nav = f'<nav aria-label="{language.page["pages"]}"><ul>{links}</ul></nav>'
    return "\n".join([nav, *articles])


def _own_words(language: Language) -> dict:
    """What a question can use besides the Hindi and English words of questions.js."""
    wording = WORDINGS[next(iter(language.styles))]
    said = wording.names | wording.letters
    return {
        "ask": language.words.ask,
        "letters": {name: said[name] for name in ASKED_LETTERS},
        "orders": language.words.orders,
        "numbers": language.words.numbers,
    }


def _with_texts(template: str, language: Language) -> str:
    """Fills in the language, the help, the buttons of the styles and all other texts."""
    helps = "\n".join(f"<li>{line}</li>" for line in language.help)
    styles = "\n".join(
        f'<button type="button" data-style="{style}" aria-pressed="false">{name}</button>'
        for style, name in language.styles.items()
    )
    filled = (
        template.replace("{{language}}", language.code)
        .replace("{{help}}", helps)
        .replace("{{styles}}", styles)
        .replace("{{start talking}}", language.asking["startTalking"])
        .replace("{{messages}}", _script_json(language.messages))
        .replace("{{asking}}", _script_json(language.asking))
    )
    for name, text in language.page.items():
        filled = filled.replace(f"{{{{{name}}}}}", text)
    return filled


def reader_page(
    title: str,
    pages: list[list[Block]],
    audio: dict[str, str] | None = None,
    head: str = "",
    top: str = "",
    foot: str = "",
    ask_at: str = "",
    language: Language = HINDI_PAGE,
) -> str:
    """audio maps a spoken line to its sound file; other lines stay with the reader.

    head, top and foot are ready HTML that a website adds around the page. ask_at is the
    address for spoken questions; without it questions can only be typed.
    """
    template = _with_texts(TEMPLATE.read_text(encoding="utf-8"), language)
    equations = equations_in([block for blocks in pages for block in blocks])
    return (
        template.replace("{{title}}", html.escape(title))
        .replace("{{head}}", head)
        .replace("{{top}}", top)
        .replace("{{foot}}", foot)
        .replace("{{questions}}", QUESTIONS.read_text(encoding="utf-8"))
        .replace("{{microphone}}", MICROPHONE.read_text(encoding="utf-8"))
        .replace("{{words}}", _script_json(_own_words(language)))
        .replace("{{askAt}}", _script_json(ask_at))
        .replace(
            "{{changes}}", _script_json(changes_from_previous(equations, language))
        )
        .replace("{{audio}}", _script_json(audio or {}))
        .replace("{{body}}", _book_html(pages, language))
    )
