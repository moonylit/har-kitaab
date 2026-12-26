"""Say what changed between two lines of working, with fixed rules.

Only what is different is said, and nothing about why it changed.
"""

from dataclasses import dataclass, replace

from har_kitaab.equation import (
    LEADERS,
    SIGNS_THAT_CAN_LEAD,
    Above,
    Frac,
    Group,
    Node,
    Num,
    Op,
    Relation,
    Root,
    Row,
    Script,
)
from har_kitaab.languages import WORDINGS
from har_kitaab.parts import parts, place_name, terms_of
from har_kitaab.speech import speak

# A longer part is not repeated, because the student has just heard it.
MOST_WORDS_REPEATED = 4
TIMES = {"times", "cdot", "."}


@dataclass(frozen=True)
class Change:
    """A part was removed if after is None and added if before is None.

    With done, the whole part stayed and was multiplied, divided, squared or cubed, and
    before or after is the number it was done with.
    """

    places: tuple[str, ...]
    before: Node | None
    after: Node | None
    is_term: bool = False
    done: str = ""


def _without_leader(node: Node) -> Node:
    """∴ or ⇒ at the start of a line is not part of the equation."""
    if isinstance(node, Relation):
        return replace(node, sides=(_without_leader(node.sides[0]), *node.sides[1:]))
    has_leader = isinstance(node, Row) and node.items[0] in map(Op, LEADERS)
    return _as_node(node.items[1:]) if has_leader else node


def _as_node(items: tuple[Node, ...]) -> Node:
    return items[0] if len(items) == 1 else Row(items)


def _terms(node: Node) -> list[tuple[Node, ...]]:
    return terms_of(node.items if isinstance(node, Row) else (node,))


def _signed(term: tuple[Node, ...]) -> tuple[Node, ...]:
    """The 5 in 5 + x is the same term as the + 5 in x + 5."""
    return term if isinstance(term[0], Op) else (Op("+"), *term)


def _in_sum(before: Node, after: Node, places: tuple[str, ...]) -> list[Change] | None:
    """The terms that came and went, or None if most went or the rest moved."""
    old, new = _terms(before), _terms(after)
    signs = {_signed(term)[0].name for term in (*old, *new)}
    if not signs <= SIGNS_THAT_CAN_LEAD:
        return None
    left = [_signed(term) for term in new]
    kept_old, kept_new = [], []
    for n, term in enumerate(old):
        if _signed(term) in left:
            place = left.index(_signed(term))
            left[place] = None
            kept_old.append(n)
            kept_new.append(place)
    if not kept_old or kept_new != sorted(kept_new):
        return None
    gone = [n for n in range(len(old)) if n not in kept_old]
    come = [n for n in range(len(new)) if n not in kept_new]
    if len(gone) > len(kept_old):
        return None
    if gone == come:
        return [Change(places, _as_node(old[n]), _as_node(new[n]), True) for n in gone]
    return [
        *(Change(places, _as_node(old[n]), None) for n in gone),
        *(Change(places, None, _as_node(new[n])) for n in come),
    ]


def _bare(node: Node) -> Node:
    """What the brackets of (x+1)² hold; they are only there to group."""
    is_plain = isinstance(node, Group) and node.opening in "([" and not node.closing
    return node.body if is_plain else node


def _is_product_of(rest: tuple[Node, ...], node: Node) -> bool:
    """The 2 in 2x + 1 multiplies only x, so a sum has to stand in brackets."""
    whole = _as_node(rest)
    if whole == node:
        return len(_terms(node)) == 1
    return _bare(whole) == node


def _done_to(node: Node, after: Node) -> tuple[str, Node | None] | None:
    """What was done to the whole node to get after, such as ("divided", 2)."""
    match after:
        case Frac(top, bottom) if _bare(top) == _bare(node):
            return "divided", bottom
        case Script(base, None, Num("2" | "3" as power)) if _bare(base) == node:
            return ("squared" if power == "2" else "cubed"), None
        case Row((Num() as by, first, *rest)) if not isinstance(first, Op | Num):
            if _is_product_of((first, *rest), node):
                return "multiplied", by
        case Row((by, Op(sign), *rest)) if sign in TIMES and rest:
            if _is_product_of(tuple(rest), node) and not isinstance(by, Above):
                return "multiplied", by
    match after:
        # The sign between vectors is a cross or a dot, not a plain "times".
        case Row((*rest, Op(sign), by)) if sign in TIMES and rest:
            if _is_product_of(tuple(rest), node) and not isinstance(by, Above):
                return "multiplied", by
    return None


def _same_frame(before: Node, after: Node) -> bool:
    """Both differ only in the parts inside them, not in a sign or bracket."""
    match before, after:
        case Relation(old, signs), Relation(new, same):
            return signs == same and len(old) == len(new)
        case Root(_, old), Root(_, new):
            return (old is None) == (new is None)
        case Group(opening, _, closing), Group(same, _, end):
            return (opening, closing) == (same, end)
        case Frac(), Frac():
            return True
    return False


def _changes(before: Node, after: Node, places: tuple[str, ...] = ()) -> list[Change]:
    if before == after:
        return []
    if act := _done_to(before, after):
        return [Change(places, None, act[1], done=act[0])]
    if act := _done_to(after, before):
        return [Change(places, act[1], None, done=f"not {act[0]}")]
    if _same_frame(before, after):
        pairs = zip(parts(before), parts(after), strict=True)
        return [
            change
            for (place, old), (_, new) in pairs
            for change in _changes(old, new, (*places, place))
        ]
    if max(len(_terms(before)), len(_terms(after))) > 1:
        in_sum = _in_sum(before, after, places)
        if in_sum:
            return in_sum
    return [Change(places, before, after)]


def _is_swapped(before: Node, after: Node) -> bool:
    return (
        isinstance(before, Relation)
        and before.signs == ("=",)
        and after == Relation(before.sides[::-1], ("=",))
    )


def _nothing_kept(before: Node, after: Node, changes: list[Change]) -> bool:
    """Every side is new, so naming the sides one by one would only be longer."""
    if not isinstance(after, Relation):
        return False
    if not _same_frame(before, after):
        return True
    sides = zip(parts(before), parts(after), strict=True)
    return changes == [Change((place,), old, new) for (place, old), (_, new) in sides]


def _by_place(changes: list[Change], whole: Node, style: str) -> dict[tuple, list[str]]:
    """What is said about each place, without what sounds the same as before."""
    forms = WORDINGS[style].forms
    said: dict[tuple, list[str]] = {}
    for change in changes:
        old, new = (
            node and speak(node, style, whole) for node in (change.before, change.after)
        )
        if change.done:
            line = forms[change.done].format(part=old or new)
        elif old == new:
            continue
        else:
            kind = _kind(old, new, change.is_term)
            line = forms[kind].format(before=old, after=new)
        said.setdefault(change.places, []).append(line)
    return said


def _kind(old: str | None, new: str | None, is_term: bool) -> str:
    if new is None:
        return "removed"
    if old is None:
        return "added"
    if len(old.split()) <= MOST_WORDS_REPEATED:
        return "changed"
    return "one part" if is_term else "now"


def what_changed(before: Node, after: Node, style: str) -> str:
    before, after = _without_leader(before), _without_leader(after)
    forms = WORDINGS[style].forms
    if before != after and _is_swapped(before, after):
        return forms["swapped"]
    # Both lines together, so that A in one and a in the other are told apart.
    whole = Relation((before, after), ("implies",))
    if speak(before, style, whole) == speak(after, style, whole):
        return forms["nothing changed"]
    changes = _changes(before, after)
    if _nothing_kept(before, after, changes):
        has_same_sides = isinstance(before, Relation) and before.sides == after.sides
        kind = "new sign" if has_same_sides else "new line"
        return forms[kind].format(after=speak(after, style, whole))
    said = _by_place(changes, whole, style)
    if said.keys() == {("left",), ("right",)} and said["left",] == said["right",]:
        return f"{forms['both sides']}: {', '.join(said['left',])}"
    lines = []
    for places, changes in said.items():
        where = ", ".join(place_name(place, style) for place in places)
        lines.append(f"{where}: {', '.join(changes)}" if where else ", ".join(changes))
    same = {"left", "right"} - {places[0] for places in said if places}
    if len(same) == 1:
        lines.append(forms["same"].format(place=place_name(same.pop(), style)))
    return forms["next change"].join(lines)
