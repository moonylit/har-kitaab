"""An accessible page that reads itself aloud and opens its equations part by part."""

import html
import json
import re
from collections.abc import Callable, Sequence
from functools import lru_cache
from itertools import pairwise, zip_longest
from pathlib import Path

from latex2mathml.converter import convert

from sumjho.brand import dressed
from sumjho.changes import what_changed
from sumjho.document import Block, Cell, Equation, Line, Prose, equations_in
from sumjho.equation import Node, ParseError, Relation, Sym, parse
from sumjho.graph import read_graph, say_graph
from sumjho.languages import APP_TEXTS, LANGUAGES, STYLE_CODES, UNCHECKED, WORDINGS
from sumjho.languages.base import ASKED_LETTERS, Language
from sumjho.languages.english import Texts
from sumjho.parts import parts, place_name
from sumjho.plain import say_as_written, with_named_signs
from sumjho.speech import SHORTENED, full_names, speak, speaker
from sumjho.sums import is_wrong, likely_print
from sumjho.tokens import LAYOUT
from sumjho.translation import (
    INDIAN,
    can_be_translated,
    has_own_words,
    in_other_words,
    words_of,
)
from sumjho.working import Steps, read_division

TEMPLATE = Path(__file__).with_name("reader_page.html")
QUESTIONS = Path(__file__).with_name("questions.js")
MICROPHONE = Path(__file__).with_name("microphone.js")
GRAPH = Path(__file__).with_name("graph.js")
SHOWN_PART = Path(__file__).with_name("shown_part.js")
HINDI_PAGE = LANGUAGES["hi"]
# Our other texts that the reading page uses too.
APP_NAMES = (
    *("all chapters", "next chapter", "sentences stay", "sentences coming"),
    *("words not checked", "original page", "who made it", "what we changed"),
)
# Letters whose power can be asked for by name.
# Not after a short form of an English book, such as Fig. or e.g.
SENTENCE_END = re.compile(
    r"(?<=[।?!])(?=\s)|(?<=[^\d\s]\.)"
    r"(?<!\b[Ff]ig\.)(?<!\bEx\.)(?<!\bNo\.)(?<!\bRs\.)(?<!\bEq\.)(?<!\bviz\.)(?<!\bDr\.)"
    r"(?<!\bMr\.)(?<!\bMrs\.)(?<!\be\.g\.)(?<!\bi\.e\.)(?=\s)"
)
# After an equation the full stop stands alone, as in "$x = 2$. Find y."
STOP_AFTER_EQUATION = re.compile(r"\.(?=\s+\S)")
# A letter in the words, such as x or 2.5x, is said as in an equation.
LETTER = re.compile(r"(?<![\w.,/])(?:\d+(?:\.\d+)?)?[a-z](?!\w|[./]\w)")
NUMBER = re.compile(r"\d+(?:\.\d+)?")
# The library writes ± and ∓ as letters, and then no space is left beside them.
LOST_SIGN = re.compile(r"<mi>(&#x0*(?:B1|2213);|[±∓])</mi>")
VERB = re.compile(r"\s*(?:है|हैं|हो|हों|होगा|होगी|होंगे|होता|होती|था|थे)(?![\u0900-\u0963])")
SIGN_VERB = re.compile(r" है(?![\u0900-\u0963])")
SAID = re.compile(r"data-said='([^']*)'")


def _part_tree(place: str, node: Node, say: Callable[[Node], str], style: str) -> dict:
    said = say(node)
    # Lets "x ki power" find the power of x.
    letter = {"letter": node.name.lower()} if isinstance(node, Sym) else {}
    return letter | {
        "place": place.partition(" ")[0] if place[-1:].isdecimal() else place,
        "text": f"{place_name(place, style)}: {said}" if place else said,
        "parts": [_part_tree(name, part, say, style) for name, part in parts(node)],
    }


def equation_tree(latex: str, style: str, language: Language = HINDI_PAGE) -> dict:
    """What is said for the equation and for every part inside it. Not to be changed."""
    return _equation_tree(latex, style, language.code)


# A page asks for the same equation several times: to show it, to say it and in its line.
@lru_cache(maxsize=16384)
def _equation_tree(latex: str, style: str, code: str) -> dict:
    language = LANGUAGES[code]
    whole = _tree_or_none(latex)
    asking = language.texts(style).asking
    if whole is None:
        said = say_as_written(latex, style)
        text = f"{asking['as written']} {said}" if said else asking["unreadable"]
        return {"place": "", "text": text, "parts": [], "plain": True}
    tree = _with_changes(
        _part_tree("", whole, speaker(whole, style), style), whole, style
    )
    if is_wrong(whole):
        tree["text"] += f". {asking['not equal']}"
        if printed := likely_print(whole):
            tree["text"] += f" {asking['perhaps']} {speak(printed, style)}"
    return tree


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


@lru_cache(maxsize=4096)
def _tree_or_none(latex: str) -> Node | None:
    try:
        return parse(latex)
    except ParseError:
        return None


def _change(
    before: Node | None, after: Node | None, style: str, language: Language
) -> str:
    if after is None:
        return language.texts(style).asking["unreadable"]
    if before is None:
        return language.texts(style).asking["previousUnreadable"]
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
    return list(dict.fromkeys([*said, *language.texts(style).messages.values()]))


def reading_texts(
    title: str, pages: list[list[Block]], style: str, language: Language = HINDI_PAGE
) -> list[str]:
    """Every line of the page read aloud from top to bottom, in one style."""
    return [
        said.get(style) or said[language.printed]
        for said in _said_in("".join(_read_aloud(title, pages, language)))
    ]


def words_to_translate(
    title: str, pages: list[list[Block]], language: Language = HINDI_PAGE
) -> list[str]:
    """Every sentence and cell with words of the book, with marks for its equations."""
    blocks = [block for page in pages for block in page if block.kind != "footer"]
    lines = [piece for b in blocks for line in b.lines for piece in _sentences(line)]
    cells = [cell.line for block in blocks for row in block.rows for cell in row]
    return list(
        dict.fromkeys(
            words_of(line)
            for line in [(Prose(title),), *lines, *cells]
            if can_be_translated(line, language.code)
        )
    )


def _said_in(page: str) -> list[dict[str, str]]:
    # Taken from the page itself, so a recording never differs from what it asks for.
    return [json.loads(html.unescape(said)) for said in SAID.findall(page)]


def _script_json(value: dict | list | str) -> str:
    return json.dumps(value, ensure_ascii=False).replace("<", "\\u003c")


def _picture(latex: str) -> str:
    """The equation as it is printed, or its LaTeX if it can't be drawn."""
    if division := read_division(latex):
        divisor, dividend, quotient = division
        after = "" if quotient is None else f" ( {quotient}"
        return f'{divisor} ) <span class="divided">{dividend}</span>{after}'
    try:
        return LOST_SIGN.sub(r"<mo>\1</mo>", convert(LAYOUT.sub(" ", latex)))
    except Exception:  # noqa: BLE001 - broken LaTeX makes the library fail in many ways
        return f"<code>{html.escape(latex)}</code>"


def _graph_data(latex: str, language: Language) -> str:
    """What the page needs to play and draw the graph of the equation, if it has one."""
    graph = read_graph(latex)
    if graph is None:
        return ""
    curve = {
        "heights": graph.heights,
        "xAxis": graph.x_axis,
        "yAxis": graph.y_axis,
        "said": {style: say_graph(graph, style) for style in language.styles},
    }
    return _data("graph", curve)


def _equation_html(latex: str, language: Language) -> str:
    trees = {style: equation_tree(latex, style, language) for style in language.styles}
    text = next(iter(trees.values()))["text"]
    texts = language.texts(next(iter(trees)))
    picture = _picture(latex)
    return (
        '<span class="equation" tabindex="0" role="application" '
        f'aria-roledescription="{texts.page["equation"]}" '
        f'aria-label="{html.escape(text)}"{_data("parts", trees)}'
        f'{_graph_data(latex, language)}><span aria-hidden="true">{picture}</span></span>'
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
        text = part.text
        if found[-1] and (stop := STOP_AFTER_EQUATION.match(text)):
            found[-1] += (Prose(stop[0]),)
            found.append(())
            text = text[stop.end() :]
        first, *later = SENTENCE_END.split(text)
        found[-1] += (Prose(first),)
        found += [(Prose(text),) for text in later]
    return found


def _said_words(text: str, style: str) -> str:
    for printed, said in LANGUAGES[STYLE_CODES[style]].read_as:
        text = re.sub(printed, said, text)
    text = with_named_signs(text, style)
    return LETTER.sub(lambda found: speak(parse(found[0]), style), text)


def _said_equation(
    latex: str, after: Prose | Equation | None, style: str, language: Language
) -> str:
    """In "x बराबर है two हो" the sentence has its own verb, so that of the sign goes."""
    text = equation_tree(latex, style, language)["text"]
    if (
        style != "hinglish"
        or not isinstance(after, Prose)
        or not VERB.match(after.text)
    ):
        return text
    said, *rest = text.partition(f". {language.texts(style).asking['not equal']}")
    return "".join([SIGN_VERB.sub("", said), *rest])


def _line_text(line: Line, style: str, language: Language) -> str:
    # An English "a" is not a letter of an equation.
    is_ours = any(isinstance(p, Prose) and INDIAN.search(p.text) for p in line)
    pauses = [
        ", " if isinstance(before, Equation) and isinstance(part, Equation) else ""
        for before, part in pairwise((None, *line))
    ]
    text = "".join(
        f"{pause} {_said_equation(part.latex, after, style, language)} "
        if isinstance(part, Equation)
        else _said_words(part.text, style)
        if is_ours
        else with_named_signs(part.text, style)
        if language.code == "en"
        else part.text
        for pause, part, after in zip(pauses, line, (*line, None)[1:], strict=True)
    )
    text = " ".join(full_names(text, style).replace(SHORTENED, " ").split())
    return re.sub(r"\s+([,;:।?!.)])", r"\1", text)


def _data(name: str, value: dict) -> str:
    """In single quotes, because JSON is full of double ones and a book has many lines."""
    text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace("'", "&#39;")
    return f" data-{name}='{text}'"


def _said(texts: dict[str, str], inside: str, tag: str = "span", more: str = "") -> str:
    """Marks a line that is read aloud, with its words in every style."""
    said = _data("said", texts) if any(texts.values()) else ""
    return f"<{tag}{said}{more}>{inside}</{tag}>" if said or more else inside


def _in_style(line: Line, style: str, language: Language) -> Line:
    words = language.translations.get(style, {}).get(words_of(line)) if line else None
    is_ours = words and can_be_translated(line, language.code)
    return in_other_words(line, words) if is_ours else line


def _stays(line: Line, style: str, language: Language) -> bool:
    """These words of the book are not there in the language of the style.

    They are left out, and the page takes those of the style that is printed: a line half
    in one language and half in another could not be said by any voice.
    """
    return (
        STYLE_CODES[style] != language.code
        and has_own_words(line, language.code)
        and words_of(line) not in language.translations.get(style, {})
    )


def _shown(line: Line, language: Language) -> str:
    """The words on the screen in every style; a number stands for one of the equations."""
    lines = {
        style: _in_style(line, style, language)
        for style in language.styles
        if not _stays(line, style, language)
    }
    # A line with words of the book is always marked, so later words find their place.
    if not line or not can_be_translated(line, language.code):
        return ""
    equations = [part for part in line if isinstance(part, Equation)]
    parts = {}
    for style, words in lines.items():
        left = list(range(len(equations)))
        parts[style] = [
            left.pop(next(i for i, n in enumerate(left) if equations[n] is part))
            if isinstance(part, Equation)
            else part.text
            for part in words
        ]
    return _data("shown", parts)


def _piece_html(line: Line, language: Language, is_said: bool = True) -> str:
    said = {
        style: _line_text(_in_style(line, style, language), style, language)
        for style in language.styles
        if is_said and not _stays(line, style, language)
    }
    return _said(said, _line_html(line, language), more=_shown(line, language))


def _page_text(name: str, language: Language, end: str = "", is_said=True) -> str:
    """One of our own texts, such as the end of the page, in every style."""
    texts = {s: language.texts(s).page[name] + end for s in language.styles}
    first = next(iter(texts.values()))
    more = _data("shown", {style: [text] for style, text in texts.items()})
    return _said(texts if is_said else {}, html.escape(first), more=more)


def _sentences_html(line: Line, language: Language) -> str:
    return "".join(_piece_html(piece, language) for piece in _sentences(line))


def _image_html(block: Block, language: Language) -> str:
    if not block.lines:
        return f"<p>{_page_text('image', language)}</p>"
    text = _sentences_html(block.lines[0], language)
    # Marked as English, so a screen reader does not say it in the voice of the page.
    described = _line_text(block.lines[0], next(iter(language.styles)), language)
    is_marked = language.code != "en" and not INDIAN.search(described)
    english = ' lang="en"' if is_marked else ""
    warning = _page_text("machine description", language)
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
    more = f"{named}{columns}{rows}{_shown(cell.line, language)}"
    return f"<{tag}{more}>{_line_html(cell.line, language)}</{tag}>"


def _footer_html(line: Line, language: Language) -> str:
    """Of the foot of a page only the page number is said, not the web address."""
    words = _line_text(line, next(iter(language.styles)), language).split()
    numbers = [word for word in words if word.isdecimal()]
    said = {
        style: " ".join([language.texts(style).page["book page"], *numbers])
        for style in language.styles
        if numbers
    }
    return _said(said, _line_html(line, language))


def _cell_text(cell: Cell, style: str, language: Language) -> str:
    text = _line_text(_in_style(cell.line, style, language), style, language)
    # Numbers and equations share a table, so they are said in the same words.
    is_maths = NUMBER.fullmatch(text) or LETTER.fullmatch(text)
    return speak(parse(text), style) if is_maths else text


def _steps_text(steps: Steps, style: str) -> str:
    """One step after the other, with its numbers said like all others on the page."""
    words = WORDINGS[style]

    def said(number: int | tuple[int, ...]) -> str:
        if isinstance(number, tuple):
            return ", ".join(map(said, number))
        return speak(parse(str(number)), style)

    lines = []
    for step in steps:
        numbers = {name: said(number) for name, number in step.numbers.items()}
        if factors := step.numbers.get("factors"):
            numbers["factors"] = f" {words.names['times']} ".join(map(said, factors))
        lines.append(words.steps[step.name].format(**numbers))
    return " ".join(lines)


def _table_html(
    rows: tuple[tuple[Cell, ...], ...],
    language: Language,
    steps: tuple[Steps, ...] = (),
) -> str:
    """Each row is one line, and its cells are said with the names of their columns."""
    is_plain = all(cell.columns == cell.rows == 1 for row in rows for cell in row)
    # shortcut: no names if any cell is wide or tall, until such a table must be heard.
    names = rows[0] if is_plain and all(cell.head == "col" for cell in rows[0]) else ()

    def row_text(n: int, style: str) -> str:
        row = rows[n]
        if steps and steps[n]:
            return _steps_text(steps[n], style)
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
            {
                style: row_text(n, style)
                for style in language.styles
                if (steps and steps[n])
                or not any(
                    _stays(cell.line, style, language) for cell in (*row, *names)
                )
            },
            "".join(_cell_html(cell, language) for cell in row),
            "tr",
        )
        if any(cell.line for cell in row)
        else f"<tr>{''.join(_cell_html(cell, language) for cell in row)}</tr>"
        for n, row in enumerate(rows)
    )
    return f'<div class="table"><table>{said}</table></div>'


def _block_html(block: Block, heading: str, language: Language) -> str:
    lines = [
        _said(
            {style: _steps_text(steps, style) for style in language.styles},
            _line_html(line, language),
        )
        if steps
        else _sentences_html(line, language)
        for line, steps in zip_longest(block.lines, block.steps)
        if line is not None
    ]
    match block.kind:
        case "heading":
            return "".join(f"<{heading}>{line}</{heading}>" for line in lines)
        case "list":
            return "<ul>" + "".join(f"<li>{line}</li>" for line in lines) + "</ul>"
        case "table":
            return _table_html(block.rows, language, block.steps)
        case "image":
            return _image_html(block, language)
        case "footer":
            return f"<p>{_footer_html(block.lines[0], language)}</p>"
    # An equation on its own line is shown larger than one in a sentence.
    is_alone = [
        all(isinstance(part, Equation) for part in line) for line in block.lines
    ]
    return "".join(
        f'<p class="alone">{line}</p>' if alone else f"<p>{line}</p>"
        for line, alone in zip_longest(lines, is_alone, fillvalue=False)
    )


def _page_html(blocks: list[Block], heading: str, language: Language) -> str:
    if not blocks:
        return f"<p>{_page_text('empty page', language)}</p>"
    return "\n".join(
        _placed(block, _block_html(block, heading, language)) for block in blocks
    )


def _placed(block: Block, text: str) -> str:
    """Tells the picture of the page where this text stands on it."""
    if len(block.place) != 4:
        return text
    place = " ".join(f"{min(max(side, 0), 1):.4f}" for side in block.place)
    return f'<div data-place="{place}">{text}</div>'


def _book_html(pages: list[list[Block]], language: Language) -> str:
    """A single page needs no page headings and no list of pages."""
    name = language.page["page"]
    if len(pages) == 1:
        body = _page_html(pages[0], "h2", language)
        return f'<article aria-label="{name}" data-ui-label="page">\n{body}\n</article>'
    numbered = list(enumerate(pages, 1))
    links = "".join(
        f'<li><a href="#p{n}">{_page_text("page", language, f" {n}", is_said=False)}</a></li>'
        for n, _ in numbered
    )
    articles = [
        f'<article aria-labelledby="p{n}">\n<h2 id="p{n}" tabindex="-1">'
        f"{_page_text('page', language, f' {n}')}</h2>\n"
        f"{_page_html(blocks, 'h3', language)}\n</article>"
        for n, blocks in numbered
    ]
    label = f'aria-label="{language.page["pages"]}" data-ui-label="pages"'
    nav = f"<nav {label}><ul>{links}</ul></nav>"
    return "\n".join([nav, *articles])


def _read_aloud(
    title: str, pages: list[list[Block]], language: Language
) -> tuple[str, str]:
    """The heading and the body, ending with a line that says the page is over."""
    body = _book_html(pages, language)
    first = next(iter(_said_in(body)), {})
    # Many pages start with their own title, which is then heard only once.
    is_repeated = first.get(language.printed) == _line_text(
        (Prose(title),), language.printed, language
    )
    heading = _piece_html((Prose(title),), language, is_said=not is_repeated)
    return heading, f"{body}\n<p>{_page_text('page end', language)}</p>"


def _own_words(style: str) -> dict:
    """What a question can use besides the Hindi and English words of questions.js."""
    words = LANGUAGES[STYLE_CODES[style]].words
    said = WORDINGS[style].names | WORDINGS[style].letters
    return {
        "ask": words.ask,
        "letters": {
            name: f"{said[name]}, {words.letters.get(name, said[name])}"
            for name in ASKED_LETTERS
        },
        "orders": words.orders,
        "numbers": words.numbers,
    }


def _label(name: str, text: str) -> str:
    return f'aria-label="{html.escape(text)}" data-ui-label="{name}"'


def _page_texts(name: str, texts: Texts | Language, language: Language) -> dict:
    more = APP_TEXTS[name]
    printed = language.styles[language.printed]
    return (
        texts.page
        | {name: more[name] for name in APP_NAMES}
        | {"translated": texts.page["translated"].replace("{printed}", printed)}
    )


def _all_texts(language: Language) -> dict:
    """Our own texts in every style."""
    return {
        name: {
            "help": texts.help,
            "page": _page_texts(name, texts, language),
            "messages": texts.messages,
            "asking": texts.asking,
        }
        for name, texts in language.style_texts.items()
    }


def _translated(title: str, language: Language) -> list[str]:
    """The styles with words from a machine. A title can also be a name of our own."""
    return [
        style for style, words in language.translations.items() if {*words} - {title}
    ]


def _untranslated(
    title: str, pages: list[list[Block]], language: Language
) -> list[str]:
    """The styles in which some sentences still have the words of the book."""
    wanted = words_to_translate(title, pages, language)
    return [
        style
        for style in language.styles
        if style != language.printed
        and not all(map(language.translations.get(style, {}).get, wanted))
    ]


def _with_texts(template: str, language: Language) -> str:
    """Fills in the language, the help, the list of the styles and all other texts."""
    helps = "\n".join(f"<li>{line}</li>" for line in language.help)
    styles = "\n".join(
        f'<option value="{style}" lang="{STYLE_CODES[style]}">{name}</option>'
        for style, name in language.styles.items()
    )
    filled = (
        template.replace("{{language}}", language.code)
        .replace("{{printed}}", language.printed)
        .replace("{{codes}}", _script_json(STYLE_CODES | {"english": "en-IN"}))
        .replace("{{unchecked}}", " ".join(UNCHECKED))
        .replace("{{help}}", helps)
        .replace("{{styles}}", styles)
        .replace("{{start talking}}", language.asking["startTalking"])
        .replace("{{texts}}", _script_json(_all_texts(language)))
    )
    for name, text in _page_texts(language.printed, language, language).items():
        filled = filled.replace(f'aria-label="{{{{{name}}}}}"', _label(name, text))
        filled = filled.replace(f">{{{{{name}}}}}<", f' data-ui="{name}">{text}<')
    return filled


def reader_page(
    title: str,
    pages: list[list[Block]],
    audio: dict[str, str] | None = None,
    head: str = "",
    top: str = "",
    book_link: str = "",
    foot: str = "",
    ask_at: str = "",
    voice_at: str = "",
    scans: Sequence[str] = (),
    language: Language = HINDI_PAGE,
    words_at: str = "",
    missing: Sequence[str] = (),
) -> str:
    """audio maps a spoken line to its sound file; other lines stay with the reader.

    head, top and foot are ready HTML that a website adds around the page. ask_at is the
    address for spoken questions; without it questions can only be typed.
    voice_at is the address that makes Sarvam's voice for a line without a recording.
    scans has the address of the picture of each page, to show it beside the text.
    words_at is where the sentences can be asked for in one of the missing styles.
    """
    template = _with_texts(dressed(TEMPLATE.read_text(encoding="utf-8")), language)
    equations = equations_in([block for blocks in pages for block in blocks])
    heading, body = _read_aloud(title, pages, language)
    return (
        template.replace("{{title}}", html.escape(title))
        .replace("{{heading}}", heading)
        .replace("{{head}}", head)
        .replace("{{top}}", top)
        .replace("{{book link}}", book_link)
        .replace("{{foot}}", foot)
        .replace("{{questions}}", QUESTIONS.read_text(encoding="utf-8"))
        .replace("{{shown part}}", SHOWN_PART.read_text(encoding="utf-8"))
        .replace("{{graph}}", GRAPH.read_text(encoding="utf-8"))
        .replace("{{microphone}}", MICROPHONE.read_text(encoding="utf-8"))
        .replace(
            "{{words}}",
            _script_json({style: _own_words(style) for style in language.styles}),
        )
        .replace("{{askAt}}", _script_json(ask_at))
        .replace("{{voiceAt}}", _script_json(voice_at))
        .replace("{{scans}}", _script_json(list(scans)))
        .replace(
            "{{word styles}}",
            _script_json(
                {
                    "translated": _translated(title, language),
                    "untranslated": _untranslated(title, pages, language),
                    "missing": list(missing),
                }
            ),
        )
        .replace("{{wordsAt}}", _script_json(words_at))
        .replace(
            "{{changes}}", _script_json(changes_from_previous(equations, language))
        )
        .replace("{{audio}}", _script_json(audio or {}))
        .replace("{{body}}", body)
    )
