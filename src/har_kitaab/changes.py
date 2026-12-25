"""Say what changed between two lines of working, with fixed rules.

Only what is different is said, and nothing about why it changed.
"""

from dataclasses import dataclass, replace

from har_kitaab.equation import (
    LEADERS,
    SIGNS_THAT_CAN_LEAD,
    Frac,
    Group,
    Node,
    Op,
    Relation,
    Root,
    Row,
)
from har_kitaab.parts import parts, place_name, terms_of
from har_kitaab.speech import speak
from har_kitaab.wording import WORDINGS

# A longer part is not repeated, because the student has just heard it.
MOST_WORDS_REPEATED = 4


@dataclass(frozen=True)
class Change:
    """A part was removed if after is None and added if before is None."""

    places: tuple[str, ...]
    before: Node | None
    after: Node | None
    is_term: bool = False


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
    said: dict[tuple[str, ...], list[str]] = {}
    for change in changes:
        old, new = (
            node and speak(node, style, whole) for node in (change.before, change.after)
        )
        if old == new:
            continue
        line = forms[_kind(old, new, change.is_term)].format(before=old, after=new)
        said.setdefault(change.places, []).append(line)
    lines = []
    for places, changes in said.items():
        where = ", ".join(place_name(place, style) for place in places)
        lines.append(f"{where}: {', '.join(changes)}" if where else ", ".join(changes))
    same = {"left", "right"} - {places[0] for places in said if places}
    if len(same) == 1:
        lines.append(forms["same"].format(place=place_name(same.pop(), style)))
    return forms["next change"].join(lines)
