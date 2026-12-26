"""An accessible page that reads itself aloud and opens its equations part by part."""

import html
import json
import re
from itertools import pairwise
from pathlib import Path

from latex2mathml.converter import convert

from sumjho.changes import what_changed
from sumjho.document import Block, Cell, Equation, Line, Prose, equations_in
from sumjho.equation import Node, ParseError, Relation, Sym, parse
from sumjho.languages import LANGUAGES, WORDINGS
from sumjho.languages.base import Language
from sumjho.parts import parts, place_name
from sumjho.speech import speak

TEMPLATE = Path(__file__).with_name("reader_page.html")
QUESTIONS = Path(__file__).with_name("questions.js")
MICROPHONE = Path(__file__).with_name("microphone.js")
HINDI_PAGE = LANGUAGES["hi"]
# Letters whose power can be asked for by name.
ASKED_LETTERS = (*"xyznmabcdpqr", "theta", "alpha", "beta")
SENTENCE_END = re.compile(r"(?<=[।?!])(?=\s)|(?<=[^\d\s]\.)(?=\s)")
# A letter in the words, such as x or 2.5x, is said as in an equation.
LETTER = re.compile(r"(?<![\w.,/])(?:\d+(?:\.\d+)?)?[a-z](?!\w|[./]\w)")
NUMBER = re.compile(r"\d+(?:\.\d+)?")
INDIAN = re.compile(r"[\u0900-\u0d7f]")
SAID = re.compile(r'data-said="([^"]*)"')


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


def reading_texts(
    title: str, pages: list[list[Block]], style: str, language: Language = HINDI_PAGE
) -> list[str]:
    """Every line of the page read aloud from top to bottom, in one style."""
    return [
        said[style] for said in _said_in("".join(_read_aloud(title, pages, language)))
    ]


def _said_in(page: str) -> list[dict[str, str]]:
    # Taken from the page itself, so a recording never differs from what it asks for.
    return [json.loads(html.unescape(said)) for said in SAID.findall(page)]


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


def _sentences(line: Line) -> list[Line]:
    """Short pieces, so after a pause little is heard twice."""
    found: list[Line] = [()]
    for part in line:
        if isinstance(part, Equation):
            found[-1] += (part,)
            continue
        first, *later = SENTENCE_END.split(part.text)
        found[-1] += (Prose(first),)
        found += [(Prose(text),) for text in later]
    return found


def _said_words(text: str, style: str, language: Language) -> str:
    for printed, said in language.read_as:
        text = re.sub(printed, said, text)
    return LETTER.sub(lambda found: speak(parse(found[0]), style), text)


def _line_text(line: Line, style: str, language: Language) -> str:
    # An English "a" is not a letter of an equation.
    is_ours = any(isinstance(p, Prose) and INDIAN.search(p.text) for p in line)
    text = "".join(
        f" {equation_tree(part.latex, style, language)['text']} "
        if isinstance(part, Equation)
        else _said_words(part.text, style, language)
        if is_ours
        else part.text
        for part in line
    )
    return re.sub(r"\s+([,;:।?!.)])", r"\1", " ".join(text.split()))


def _said(texts: dict[str, str], inside: str, tag: str = "span") -> str:
    """Marks a line that is read aloud, with its words in every style."""
    if not any(texts.values()):
        return inside
    data = html.escape(json.dumps(texts, ensure_ascii=False))
    return f'<{tag} data-said="{data}">{inside}</{tag}>'


def _own_line(text: str, language: Language) -> str:
    return _said(dict.fromkeys(language.styles, text), html.escape(text))


def _sentences_html(line: Line, language: Language) -> str:
    return "".join(
        _said(
            {style: _line_text(piece, style, language) for style in language.styles},
            _line_html(piece, language),
        )
        for piece in _sentences(line)
    )


def _image_html(block: Block, language: Language) -> str:
    if not block.lines:
        return f"<p>{_own_line(language.page['image'], language)}</p>"
    text = _sentences_html(block.lines[0], language)
    # Marked as English, so a screen reader does not say it in the voice of the page.
    described = _line_text(block.lines[0], next(iter(language.styles)), language)
    english = "" if INDIAN.search(described) else ' lang="en"'
    warning = _own_line(language.page["machine description"], language)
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


def _footer_html(line: Line, language: Language) -> str:
    """Of the foot of a page only the page number is said, not the web address."""
    words = _line_text(line, next(iter(language.styles)), language).split()
    numbers = [word for word in words if word.isdecimal()]
    said = " ".join([language.page["book page"], *numbers]) if numbers else ""
    return _said(dict.fromkeys(language.styles, said), _line_html(line, language))


def _cell_text(cell: Cell, style: str, language: Language) -> str:
    text = _line_text(cell.line, style, language)
    # Numbers and equations share a table, so they are said in the same words.
    is_maths = NUMBER.fullmatch(text) or LETTER.fullmatch(text)
    return speak(parse(text), style) if is_maths else text


def _table_html(rows: tuple[tuple[Cell, ...], ...], language: Language) -> str:
    """Each row is one line, and its cells are said with the names of their columns."""
    is_plain = all(cell.columns == cell.rows == 1 for row in rows for cell in row)
    # shortcut: no names if any cell is wide or tall, until such a table must be heard.
    names = rows[0] if is_plain and all(cell.head == "col" for cell in rows[0]) else ()

    def row_text(row: tuple[Cell, ...], style: str) -> str:
        texts = [_cell_text(cell, style, language) for cell in row]
        heads = [_cell_text(name, style, language) for name in names]
        return ", ".join(
            f"{heads[n]}: {text}"
            if n < len(heads) and heads[n] and row[n].head != "col"
            else text
            for n, text in enumerate(texts)
            if text
        )

    said = "".join(
        _said(
            {style: row_text(row, style) for style in language.styles},
            "".join(_cell_html(cell, language) for cell in row),
            "tr",
        )
        if any(cell.line for cell in row)
        else f"<tr>{''.join(_cell_html(cell, language) for cell in row)}</tr>"
        for row in rows
    )
    return f'<div class="table"><table>{said}</table></div>'


def _block_html(block: Block, heading: str, language: Language) -> str:
    lines = [_sentences_html(line, language) for line in block.lines]
    match block.kind:
        case "heading":
            return "".join(f"<{heading}>{line}</{heading}>" for line in lines)
        case "list":
            return "<ul>" + "".join(f"<li>{line}</li>" for line in lines) + "</ul>"
        case "table":
            return _table_html(block.rows, language)
        case "image":
            return _image_html(block, language)
        case "footer":
            return f"<p>{_footer_html(block.lines[0], language)}</p>"
    return "".join(f"<p>{line}</p>" for line in lines)


def _page_html(blocks: list[Block], heading: str, language: Language) -> str:
    if not blocks:
        return f"<p>{_own_line(language.page['empty page'], language)}</p>"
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
        f'<article aria-labelledby="p{n}">\n<h2 id="p{n}" tabindex="-1">'
        f"{_own_line(f'{name} {n}', language)}</h2>\n"
        f"{_page_html(blocks, 'h3', language)}\n</article>"
        for n, blocks in numbered
    ]
    nav = f'<nav aria-label="{language.page["pages"]}"><ul>{links}</ul></nav>'
    return "\n".join([nav, *articles])


def _read_aloud(
    title: str, pages: list[list[Block]], language: Language
) -> tuple[str, str]:
    """The heading and the body, ending with a line that says the page is over."""
    body = _book_html(pages, language)
    first = next(iter(_said_in(body)), {})
    # Many pages start with their own title, which is then heard only once.
    is_repeated = title in first.values()
    heading = html.escape(title) if is_repeated else _own_line(title, language)
    end = _own_line(language.page["page end"], language)
    return heading, f"{body}\n<p>{end}</p>"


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
    heading, body = _read_aloud(title, pages, language)
    return (
        template.replace("{{title}}", html.escape(title))
        .replace("{{heading}}", heading)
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
        .replace("{{body}}", body)
    )
