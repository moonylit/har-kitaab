// Marks the part of a printed equation that is being said. The parts come from our own
// reading of the equation and the picture from another one, so each step looks for the same
// place in the picture and gives up if it is not certain. Then the whole equation stays marked.
const RELATION_SIGNS = "=<>≠≤≥⩽⩾~∼≅≃∥∦⊥≈≡∝∈∉⊂⊆⊄⊃⊇→⇒⇔∣∤";
const OPERATOR_SIGNS = "+-−±∓×÷·⋅∗∪∩∖∘";
const OPENING = "([{⟨⌊⌈";
const CLOSING = ")]}⟩⌋⌉";
const FRACTION = ["top", "bottom"];
const SCRIPTS = { msup: ["base", "power"], msub: ["base", "sub"], msubsup: ["base", "sub", "power"] };
let shownPart;

// Some signs, such as ±, come as if they were letters.
function signOf(element) {
  const text = element.textContent.trim();
  const isSign = element.localName === "mo"
    || (element.localName === "mi" && text !== "" && (OPERATOR_SIGNS + RELATION_SIGNS).includes(text));
  return isSign ? text : "";
}
const isRelation = ([first]) => signOf(first) !== "" && RELATION_SIGNS.includes(signOf(first));
const isSign = (unit) => unit.length === 1 && signOf(unit[0]) !== "";
const isBracket = (unit) => unit.length > 1;

// What stands beside each other, with everything inside a pair of brackets as one.
function unitsOf(elements) {
  let inside = elements;
  while (inside.length === 1 && ["mrow", "mstyle"].includes(inside[0].localName)) {
    inside = [...inside[0].children];
  }
  const units = [];
  let open = 0;
  for (const element of inside) {
    const sign = signOf(element);
    const closes = sign !== "" && CLOSING.includes(sign);
    if (closes && !open) return [];
    if (open) units.at(-1).push(element);
    else units.push([element]);
    if (closes) open -= 1;
    if (sign !== "" && OPENING.includes(sign)) open += 1;
  }
  return open ? [] : units;
}

// Cuts before each sign that starts something new, as "+ 5x" in x² + 5x.
function termsOf(units) {
  const terms = [];
  units.forEach((unit, index) => {
    const isNew = isSign(unit) && !(index && isSign(units[index - 1]));
    if (isNew || !terms.length) terms.push([]);
    terms.at(-1).push(unit);
  });
  return terms;
}

function sidesOf(units) {
  const sides = [[]];
  units.forEach((unit) => isRelation(unit) ? sides.push([]) : sides.at(-1).push(unit));
  return sides;
}

function stepInto(elements, place, index, count) {
  const units = unitsOf(elements);
  const only = (test) => {
    const found = units.filter(test);
    return found.length === 1 ? found[0] : null;
  };
  const single = (names) => only((unit) => !isBracket(unit) && names.includes(unit[0].localName))?.[0];
  if (["left", "right", "side"].includes(place)) {
    const sides = sidesOf(units);
    return sides.length === count && sides.every((side) => side.length) ? sides[index].flat() : null;
  }
  if (FRACTION.includes(place)) {
    const fraction = single(["mfrac"]);
    return fraction ? [fraction.children[FRACTION.indexOf(place)]] : null;
  }
  if (["base", "sub", "power"].includes(place)) {
    const script = single(Object.keys(SCRIPTS));
    const at = script ? SCRIPTS[script.localName].indexOf(place) : -1;
    return at >= 0 ? [script.children[at]] : null;
  }
  if (place === "in root" || place === "index") {
    const root = single(["msqrt", "mroot"]);
    if (root?.localName === "mroot") return [root.children[place === "index" ? 1 : 0]];
    return root && place === "in root" ? [...root.children] : null;
  }
  if (place === "in bracket") return only(isBracket)?.slice(1, -1) ?? null;
  if (place) return null;
  const terms = termsOf(units);
  if (terms.length === count) return terms[index].flat();
  const things = units.filter((unit) => !isSign(unit));
  return things.length === count ? things[index] : null;
}

function showPart(element, tree, path) {
  shownPart?.replaceWith(...shownPart.childNodes);
  shownPart = null;
  const math = element.querySelector("math");
  if (!math || !path.length || tree.plain) return;
  let elements = [...math.children];
  let part = tree;
  for (const index of path) {
    const { parts } = part;
    part = parts[index];
    elements = stepInto(elements, part.place, index, parts.length);
    if (!elements?.length) return;
  }
  const [first] = elements;
  // On its own a minus would stand closer to what follows it.
  if (signOf(first) && first.previousElementSibling) first.setAttribute("form", "infix");
  shownPart = document.createElementNS(math.namespaceURI, "mrow");
  shownPart.classList.add("part");
  first.before(shownPart);
  shownPart.append(...elements);
  const box = shownPart.getBoundingClientRect();
  const around = element.getBoundingClientRect();
  if (box.left < around.left || box.right > around.right) {
    element.scrollLeft += box.left - around.left - (around.width - box.width) / 2;
  }
}
