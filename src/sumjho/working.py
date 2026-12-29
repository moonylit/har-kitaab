"""Tell how a sum was worked out on paper, step by step, as a teacher does.

A long division or an LCM table is clear to the eye, but its numbers alone say nothing to
the ear. Every step here is worked out again, and nothing is said that does not come out.
"""

import math
import re
from dataclasses import dataclass, field
from itertools import pairwise


@dataclass(frozen=True)
class Step:
    """One sentence: the name of its words in Wording.steps, and its numbers."""

    name: str
    numbers: dict[str, int | tuple[int, ...]] = field(default_factory=dict)


Steps = tuple[Step, ...]

# Larger numbers are not worked by hand; this also keeps broken input cheap.
MOST_DIGITS = 12
# How many lines of a division may be misread before the next one that fits.
MISREAD_LINES = 1
MOST_LETTERS = 200

ONLY_LOOKS = re.compile(
    r"\\h?phantom\s*\{[^{}]*\}|\\(?:hspace|vspace|cline|color)\*?\s*\{[^{}]*\}"
    r"|\\(?:left|right|[bB]igg?[lrm]?|overline|underline|smash|hline|q?quad|text|mathrm"
    r"|mathbf|displaystyle|boxed|big)(?![A-Za-z])|\\[,;:! ]|[{}$&~]"
)
TIMES = r"(?:\\times|\\cdot|[×xX*])"
DIVISION = r"(\d+)\s*\\?\)\s*(\d+)(?:\s*[()]?\s*(\d+)(?!\d|\s*\\?\)))?"
ONE_DIVISION = re.compile(DIVISION + r"\s*\)?\s*\.?")
# The last line of a division: 0, or a cross for nothing left.
NOTHING = re.compile(rf"0|{TIMES}")
NUMBER = re.compile(r"[-−–]?\s*(\d+)")
PIECE = re.compile(rf"{DIVISION}|[-−–]?\s*\d+(?!\d|\s*\\?\))|{TIMES}")
NUMBERS = re.compile(r"\d+(?:\s*,\s*\d+)*")
SIGNED = re.compile(rf"(\+|[-−–]|{TIMES})?\s*(\d+)\s*({TIMES})?")


def plain(text: str) -> str:
    """The numbers and signs of one line, without how they are drawn."""
    text = re.sub(r"\\enclose\s*\{longdiv\}", ")", text)
    text = re.sub(r"(?<=\d),(?=\d{2,3}(?!\d))", "", text)
    return " ".join(ONLY_LOOKS.sub(" ", text).split())


def read_division(text: str) -> tuple[int, int, int | None] | None:
    """Divisor, dividend and quotient; "2) 48" alone is the second question."""
    found = ONE_DIVISION.fullmatch(plain(text))
    if not found or any(len(n or "") > MOST_DIGITS for n in found.groups()):
        return None
    has_sign = "line" in text or "longdiv" in text or "(" in text
    if not has_sign:
        return None
    return int(found[1]), int(found[2]), int(found[3]) if found[3] else None


def is_division(text: str) -> bool:
    return read_division(text) is not None


def cut_division(text: str) -> list[str]:
    """A whole long division read as a single line, as the lines of the book."""
    said = plain(text)
    pieces = [found[0].strip() for found in PIECE.finditer(said)]
    is_whole = "".join(pieces).replace(" ", "") == said.replace(" ", "")
    if len(pieces) < 2 or not is_whole or r"\overline" not in text:
        return [text]
    lines = [
        rf"{found[1]} \overline{{)}}{found[2]}({found[3] or ''}}}"
        if (found := ONE_DIVISION.fullmatch(piece))
        else piece
        for piece in pieces
    ]
    return lines if len(division_steps(lines)) == len(lines) else [text]


def _take_away(whole: int, part: int) -> Step:
    name = "take away" if whole > part else "take away all"
    return Step(name, {"m": whole, "p": part, "r": whole - part})


def _divided(dividend: int, divisor: int) -> list[tuple[int, list[Step]]]:
    """Every line of one long division: the number printed there and what is said.

    The first is the line with both numbers. After it come, for every digit of the
    quotient that is not 0, what is taken away and what is then left.
    """
    current, brought, skipped = 0, "", False
    rounds: list[tuple[int, int, str, bool]] = []
    for digit in str(dividend):
        current, brought = current * 10 + int(digit), brought + digit
        if times := current // divisor:
            rounds.append((current, times, brought if rounds else "", skipped))
            current, brought, skipped = current % divisor, "", False
        elif rounds:
            skipped = True
    first, times, _, _ = rounds[0]
    name = "divide" if first == dividend else "divide digits"
    numbers = {"n": dividend, "d": divisor, "m": first, "q": times}
    lines = [(dividend, [Step(name, numbers)])]
    for n, (whole, times, _, _) in enumerate(rounds):
        product = times * divisor
        taken = Step("times", {"d": divisor, "q": times, "p": product})
        away = _take_away(whole, product)
        lines.append((product, [taken, away] if times > 1 else [away]))
        if n + 1 == len(rounds):
            continue
        below, again, down, has_zero = rounds[n + 1]
        steps = [Step("bring down", {"digits": tuple(map(int, down)), "m": below})]
        if has_zero:
            steps.append(Step("zero in quotient"))
        steps.append(Step("goes", {"m": below, "d": divisor, "q": again}))
        lines.append((below, steps))
    left = Step("left", {"r": current}) if current else Step("nothing left")
    if brought:
        down = Step("bring down", {"digits": tuple(map(int, brought)), "m": current})
        lines.append((current, [down, Step("zero in quotient"), left]))
    else:
        lines.append((current, [left]))
    return lines


def _numbers(line: str) -> tuple[int, int, int | None] | int | None:
    """What a line of a division holds: a division, a number, or 0 for nothing left."""
    said = plain(line)
    if found := read_division(line):
        return found
    if NOTHING.fullmatch(said):
        return 0
    found = NUMBER.fullmatch(said)
    return int(found[1]) if found and len(found[1]) <= MOST_DIGITS else None


def _is_right(division: tuple[int, int, int | None]) -> bool:
    divisor, dividend, quotient = division
    return 0 < divisor <= dividend and quotient in (None, dividend // divisor)


def division_steps(lines: list[str]) -> list[Steps]:
    """The steps for each line that belongs to the working at the start; maybe none.

    Often the rest of one division divides the next one, which finds the HCF.
    """
    read = [_numbers(line) for line in lines]
    if not read or not isinstance(read[0], tuple) or not _is_right(read[0]):
        return []
    said: list[list[Step]] = []
    first = read[0]
    count, position = 0, 0
    while True:
        divisor, dividend, _ = read[position]
        (_, [opening]), *waiting = _divided(dividend, divisor)
        if count:
            said.append([Step(f"next {opening.name}", opening.numbers)])
        else:
            said.append([Step("start"), opening])
        count += 1
        position += 1
        rest = dividend % divisor
        while waiting and position < len(read):
            here = read[position]
            if isinstance(here, tuple) or here is None:
                break
            values = [value for value, _ in waiting]
            if here in values:
                fits = values.index(here)
                # A line that was not read is still told, with the line before it.
                for _, missing in waiting[:fits]:
                    said[-1] += missing
                said.append(list(waiting[fits][1]))
                del waiting[: fits + 1]
            elif _goes_on(read[position + 1 :], values[1:], rest, divisor):
                wrong = Step("misread", {"read": here, "right": values[0]})
                said.append([wrong, *waiting[0][1]])
                del waiting[0]
            else:
                break
            position += 1
        after = read[position] if position < len(read) else None
        goes_on = (
            isinstance(after, tuple)
            and rest
            and after[:2] == (rest, divisor)
            and _is_right(after)
        )
        for _, missing in waiting:
            # What is left was just said, when it was taken away.
            is_told = [step.name for step in missing] == ["left"]
            said[-1] += [] if is_told else missing
        if not goes_on:
            break
    if count > 1 and not rest:
        numbers = {"a": first[0], "b": first[1], "g": divisor}
        said[-1].append(Step("hcf", numbers))
    return [tuple(steps) for steps in said]


def _goes_on(after: list, values: list[int], rest: int, divisor: int) -> bool:
    """Whether the lines after a misread number still belong to the same working."""
    return any(
        (isinstance(here, tuple) and rest and here[:2] == (rest, divisor))
        or (isinstance(here, int) and here in values and here > 0)
        for here in after[:MISREAD_LINES]
    )


def _next_row(numbers: tuple[int, ...], divisor: int) -> tuple[int, ...]:
    return tuple(n if n % divisor else n // divisor for n in numbers)


def ladder_steps(rows: list[tuple[str, ...]]) -> list[Steps]:
    """The steps of a table that finds the LCM or the factors, a row at a time.

    Each row is a divisor and the numbers beside it; the last one has only numbers.
    Some books write the divisor on the right.
    """
    if len(rows) < 2 or any(len(row) != 2 for row in rows):
        return []
    cells = [tuple(plain(cell).rstrip(".") for cell in row) for row in rows]
    return _ladder(cells) or _ladder([(right, left) for left, right in cells])


def _ladder(cells: list[tuple[str, str]]) -> list[Steps]:
    divisors, lists = [], []
    for divisor, numbers in cells:
        is_short = len(divisor) <= MOST_DIGITS and len(numbers) <= MOST_LETTERS
        if not is_short or not re.fullmatch(r"\d*", divisor):
            return []
        if not NUMBERS.fullmatch(numbers):
            return []
        divisors.append(int(divisor) if divisor else None)
        lists.append(tuple(int(n) for n in numbers.split(",")))
    *before_last, last = divisors
    has_wrong = any(d is not None and d < 2 for d in divisors) or None in before_last
    if has_wrong or any(0 in numbers for numbers in lists):
        return []
    right = [
        _next_row(numbers, divisor) == after != numbers
        for (numbers, after), divisor in zip(pairwise(lists), divisors, strict=False)
    ]
    # Two rows of a plain table may fit by chance, but not with an empty corner.
    is_sure = last is None or len(lists) > 2
    # A single wrong row was misread; more than that is another kind of table.
    is_misread = last is None and right.count(False) == 1 < len(right)
    if not is_sure or not (all(right) or is_misread):
        return []
    said: list[list[Step]] = []
    has_told_same = False
    # Every row says the numbers printed in it and no others, so none is heard twice.
    for n, (divisor, numbers) in enumerate(zip(divisors, lists, strict=True)):
        goes_on = n > 0 and right[n - 1]
        if divisor is None:
            steps = [Step("ladder end", {"nums": numbers})]
        elif _next_row(numbers, divisor) == numbers or not all(right[n : n + 1]):
            as_read = Step("ladder as read", {"d": divisor, "nums": numbers})
            steps = [as_read, Step("check with book")]
        elif goes_on:
            steps = [Step("ladder gives", {"nums": numbers})]
        else:
            steps = [Step("ladder", {"nums": numbers, "d": divisor})]
        if goes_on and not has_told_same:
            above = divisors[n - 1]
            if same := tuple(number for number in lists[n - 1] if number % above):
                # Once is enough to learn the rule.
                steps.append(Step("ladder same", {"d": above, "same": same}))
                has_told_same = True
        if steps[0].name == "ladder gives":
            steps.append(Step("ladder next", {"d": divisor}))
        said.append(steps)
    said[0].insert(0, Step("start"))
    if all(right):
        if last is not None:
            # The book stops before the last result, so no row below says it.
            below = _next_row(lists[-1], last)
            said[-1] += [Step("ladder gives", {"nums": below})] * (below != lists[-1])
        said[-1] += _ladder_result(divisors, lists)
    return [tuple(steps) for steps in said]


def _ladder_result(
    divisors: list[int | None], lists: list[tuple[int, ...]]
) -> list[Step]:
    last = lists[-1] if divisors[-1] is None else _next_row(lists[-1], divisors[-1])
    factors = tuple(n for n in (*filter(None, divisors), *last) if n > 1)
    if len(lists[0]) == 1:
        return [Step("factors", {"n": lists[0][0], "factors": factors})]
    if math.prod(factors) == math.lcm(*lists[0]):
        return [Step("lcm", {"nums": lists[0], "lcm": math.lcm(*lists[0])})]
    return []


def ladders_beside(rows: list[list[str]]) -> list[tuple[int, int]]:
    """The two columns of each such table, if some of them stand side by side."""
    columns = [n for n, cells in enumerate(zip(*rows, strict=True)) if any(cells)]
    if len(columns) < 4 or len(columns) % 2:
        return []
    pairs = list(zip(columns[::2], columns[1::2], strict=True))
    tables = [
        [(row[left], row[right]) for row in rows if row[left] or row[right]]
        for left, right in pairs
    ]
    return pairs if all(map(ladder_steps, tables)) else []


def column_steps(lines: list[str]) -> list[Steps]:
    """Numbers added, taken away or multiplied under each other, with the result last."""
    read = [SIGNED.fullmatch(plain(line)) for line in lines]
    if len(read) < 3 or None in read or any(len(r[2]) > MOST_DIGITS for r in read):
        return []
    values = [int(found[2]) for found in read]
    signs = [found[1] or "" for found in read]
    *numbers, result = values
    if signs[-1] or signs[0]:
        return []
    said: list[Steps] = [()] * len(values)
    if "+" in signs and set(signs[1:-1]) <= {"", "+"} and sum(numbers) == result:
        said[-1] = (Step("add", {"nums": tuple(numbers), "sum": result}),)
    elif len(values) == 3 and signs[1] in ("-", "−", "–") and signs[1]:
        if numbers[0] - numbers[1] != result:
            return []
        said[-1] = (_take_away(*numbers),)
    elif signs[1] and re.fullmatch(TIMES, signs[1]):
        return _multiplied(values, said)
    else:
        return []
    return said


def _multiplied(values: list[int], said: list[Steps]) -> list[Steps]:
    one, other, *partial, result = values
    if one * other != result:
        return []
    whole = Step("times", {"d": one, "q": other, "p": result})
    if not partial:
        said[-1] = (whole,)
        return said
    digits = [
        int(digit) * 10**n
        for n, digit in enumerate(reversed(str(other)))
        if digit != "0"
    ]
    if len(digits) != len(partial):
        return []
    products = [one * digit for digit in digits]
    for n, (product, digit, printed) in enumerate(
        zip(products, digits, partial, strict=True)
    ):
        # The second line is printed as 92, 920 or 92x, and all of them mean 920.
        if str(product).rstrip("0") != str(printed).rstrip("0"):
            return []
        said[n + 2] = (Step("times", {"d": one, "q": digit, "p": product}),)
    said[-1] = (Step("add", {"nums": tuple(products), "sum": result}),)
    return said
