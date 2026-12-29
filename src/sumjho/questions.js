// Questions such as "denominator phir se bolo". Fixed words find a part of the open
// equation and its own line is read out. Nothing is guessed and no AI writes answers.
const PLACES = {
  numerator: ["top"],
  denominator: ["bottom"],
  above: ["top", "upper number", "upper"],
  below: ["bottom", "lower number", "lower"],
  root: ["in root"],
  power: ["power"],
  left: ["left", "side"],
  right: ["right", "side"],
};
const ASK_WORDS = {
  again: "फिर से, फिरसे, दोबारा, दुबारा, पुनः, रिपीट, phir se, fir se, phirse, firse, dobara, dubara, repeat, again, once more",
  slow: "धीरे, धीमे, धीमा, आराम से, स्लो, स्लोली, स्लोअर, dheere, dhire, dheere se, dheeme, dhime, aaram se, aram se, slow, slowly, slower",
  numerator: "अंश, न्यूमरेटर, न्यूमेरेटर, numerator, ansh, हर के ऊपर, har ke upar, har ke uper, denominator ke upar, denominator ke uper, denominator के ऊपर, above the denominator, over the denominator",
  denominator: "हर, डिनॉमिनेटर, डिनोमिनेटर, डीनॉमिनेटर, डेनोमिनेटर, denominator, har, अंश के नीचे, ansh ke neeche, ansh ke niche, numerator ke neeche, numerator ke niche, numerator के नीचे, below the numerator, under the numerator",
  above: "ऊपर, टॉप, upar, uper, oopar, top",
  below: "नीचे, बॉटम, neeche, niche, neechey, bottom",
  root: "मूल, वर्गमूल, घनमूल, रूट, अंडर रूट, स्क्वायर रूट, mool, vargmool, ghanmool, root, under root, square root, cube root",
  power: "घात, घातांक, पावर, पॉवर, ghat, ghaat, ghatank, power, exponent",
  left: "बायाँ, बाएँ, बाईं, बायीं, लेफ्ट, एलएचएस, baya, baaya, bayan, baayan, baye, baaye, bayen, baayen, left, lhs, l h s",
  right: "दायाँ, दाएँ, दाईं, दायीं, राइट, आरएचएस, daya, daaya, dayan, daayan, daye, daaye, dayen, daayen, right, rhs, r h s",
  next: "अगला, अगली, अगले, आगे, नेक्स्ट, agla, agli, agle, aage, next",
  back: "पिछला, पिछली, पिछले, पीछे, बैक, pichla, pichhla, pichli, pichhli, pichle, peeche, piche, back, previous",
  change: "क्या बदला, बदला, बदली, बदले, बदल गया, बदलाव, फ़र्क़, अंतर, चेंज, चेंज्ड, badla, badli, badle, badal gaya, badlav, badlaav, fark, farq, antar, changed, change, difference",
  // Only together with "change", because every other question is about this equation.
  before: "पिछली लाइन से, पिछली लाइन में, इस लाइन में, पिछले स्टेप से, पिछले समीकरण से, pichli line se, pichhli line se, pichle step se, pichle equation se, is line me, is line mein, in this line, from the last line, from the previous line",
  // These change what is asked, or point at something that has no rule yet. "पहले" is
  // here because it also means "before anything else", not only the first one.
  other: "नहीं, मत, nahi, nahin, mat, not, इंडेक्स, index, कोष्ठक, ब्रैकेट, bracket, आधार, बेस, base, सीमा, लिमिट, limit, पंक्ति, लाइन, row, line, हर बार, हर किताब, हर एक, हर हिस्सा, har baar, har kitaab, har ek, har hissa, मूल का घातांक, रूट का घातांक, mool ka ghatank, root ka ghatank, रूट के नीचे, मूल के नीचे, root ke neeche, root ke niche, mool ke neeche, वर्गमूल के नीचे, वर्गमूल के ऊपर, मूल के ऊपर, रूट के ऊपर, root ke upar, root ke uper, mool ke upar, square root ke neeche, square root ke niche, square root ke upar, below the root, above the root, "
    + "अंश के ऊपर, हर के नीचे, ansh ke upar, har ke neeche, numerator ke upar, denominator ke neeche, denominator ke niche, above the numerator, below the denominator, under the denominator, "
    + "पहले, pehle, pahle, a power",
};
// The x in "x ki power". Single letters such as x are understood as they are.
const LETTER_WORDS = {
  x: "एक्स", y: "वाई", z: "ज़ेड", n: "एन", m: "एम", a: "ए", b: "बी", c: "सी", d: "डी",
  p: "पी", q: "क्यू", r: "आर", theta: "थीटा, theta, θ", alpha: "अल्फा, alpha, α", beta: "बीटा, beta, β",
};
// The "doosra" in "doosra denominator".
const ORDER_WORDS = [
  "पहला, पहली, pehla, pehli, pahla, pahli, first",
  "दूसरा, दूसरी, दूसरे, dusra, dusri, dusre, doosra, doosri, doosre, second",
  "तीसरा, तीसरी, तीसरे, tisra, tisri, tisre, teesra, teesri, teesre, third",
  "चौथा, चौथी, चौथे, chautha, chauthi, chauthe, fourth",
];
const NUMBER_WORDS = [
  "एक, पहला, पहली, पहले, वन, ek, pehla, pahla, pehli, pahli, one, first",
  "दो, दूसरा, दूसरी, दूसरे, टू, do, dusra, doosra, dusri, doosri, two, second",
  "तीन, तीसरा, तीसरी, थ्री, teen, tisra, teesra, tisri, teesri, three, third",
  "चार, चौथा, चौथी, फोर, char, chaar, chautha, chauthi, four, fourth",
  "पाँच, पाँचवाँ, फाइव, panch, paanch, five, fifth",
  "छह, छः, छठा, छठी, सिक्स, chhah, chhe, che, six, sixth",
  "सात, सातवाँ, सेवन, saat, sat, seven, seventh",
  "आठ, आठवाँ, एट, aath, ath, eight, eighth",
  "नौ, नौवाँ, नाइन, nau, nine, ninth",
];
const AROUND_A_NUMBER = "नंबर, नम्बर, वाला, वाली, वाले, ऑप्शन, number, nambar, wala, wali, wale, option, the";

// Words of the language of each style, on top of the ones above.
const OWN = {{words}};

// The same word has several spellings: with or without a dot, ँ or ं, any digits.
function wordsOf(text) {
  const plain = text.toLowerCase().normalize("NFD")
    .replace(/[\u093c\u09bc\u200b-\u200d]/g, "").replaceAll("ँ", "ं")
    .replace(/[०-९০-৯౦-౯௦-௯]/g, (digit) => (digit.charCodeAt(0) & 15) - 6)
    // An English word or a letter often gets an ending: "denominatorमध्ये", "xचा".
    .replace(/([a-z])(?=[\u0900-\u0dff])/g, "$1 ");
  // Tamil adds a sound to a word for the next one: "மெதுவாகச் சொல்".
  return (plain.match(/[\p{L}\p{M}\p{N}]+/gu) ?? []).map((word) => word.replace(/(?<=.)[கசதப]்$/u, ""));
}

const listOf = (text) => text.split(",").map((phrase) => wordsOf(phrase).join(" "));
const counted = (texts) => texts
  .flatMap((text, index) => listOf(text).map((word) => [word, index + 1]));
const BESIDE_NUMBER = new Set(listOf(AROUND_A_NUMBER));
let PHRASES;
let LETTERS;
let ORDERS;
let NUMBERS;
let LONGEST;
function useQuestionWords(own) {
  PHRASES = new Map([ASK_WORDS, own.ask].flatMap(Object.entries)
    .flatMap(([asked, text]) => listOf(text).map((phrase) => [phrase, asked])));
  LETTERS = new Map([LETTER_WORDS, own.letters].flatMap(Object.entries)
    .flatMap(([letter, text]) => listOf(text).map((word) => [word, letter])));
  ORDERS = new Map([...counted(ORDER_WORDS), ...counted(own.orders)]);
  NUMBERS = new Map([...counted(NUMBER_WORDS), ...counted(own.numbers), ...counted(own.orders)]);
  LONGEST = Math.max(...[...PHRASES.keys()].map((phrase) => phrase.split(" ").length));
}

// "do" is two in Hindi but also ends "bata do", so a number has to stand alone.
function numberIn(text) {
  const left = wordsOf(text).filter((word) => !BESIDE_NUMBER.has(word));
  if (left.length !== 1) return null;
  return /^\d+$/.test(left[0]) ? Number(left[0]) : NUMBERS.get(left[0]) ?? null;
}

// What is asked for, or null if the words match nothing or do not go together.
function understand(text) {
  const words = wordsOf(text);
  const asked = new Set();
  const letters = new Set();
  const orders = new Set();
  for (let start = 0; start < words.length;) {
    let length = Math.min(LONGEST, words.length - start);
    while (length > 1 && !PHRASES.has(words.slice(start, start + length).join(" "))) length--;
    const found = PHRASES.get(words.slice(start, start + length).join(" "));
    const word = words[start];
    if (found) asked.add(found);
    else if (LETTERS.has(word) || /^[a-z]$/.test(word)) letters.add(LETTERS.get(word) ?? word);
    else if (ORDERS.has(word)) orders.add(ORDERS.get(word));
    else if (/\d/.test(word)) asked.add("other");
    start += length;
  }
  if (asked.has("change")) {
    const isClear = !asked.has("other") && !asked.has("next") && !letters.size && !orders.size;
    return isClear ? { parts: [], slow: asked.has("slow"), change: true } : null;
  }
  // "ऊपर वाला numerator" names one part twice, not a part inside a part.
  if (asked.has("numerator")) asked.delete("above");
  if (asked.has("denominator")) asked.delete("below");
  const parts = [...asked].filter((name) => PLACES[name]);
  const moves = [...asked].filter((name) => name === "next" || name === "back");
  const fits = moves.length === 0 || (moves.length === 1 && parts.length === 0);
  // A letter only says whose power is meant, and "doosra" only counts one kind of part.
  if (letters.size > (asked.has("power") ? 1 : 0)) return null;
  if (orders.size > (parts.length === 1 ? 1 : 0)) return null;
  if (!asked.size || asked.has("other") || asked.has("before") || !fits) return null;
  const [letter] = letters;
  const [order] = orders;
  return { parts, move: moves[0], slow: asked.has("slow"), letter, order };
}

function partsUnder(part, steps = [], places = []) {
  return part.parts.flatMap((inner, index) => {
    const base = inner.place === "power" && part.parts.find(({ place }) => place === "base");
    const here = { steps: [...steps, index], places: [...places, inner.place], of: base?.letter };
    return [here, ...partsUnder(inner, here.steps, here.places)];
  });
}

const isWithin = (steps, outer) => outer.every((step, index) => steps[index] === step);

// Every part that the words fit. For "left side ka denominator" one name is the part
// and the others are around it, in either order. With a letter it is that letter's power.
function findParts(tree, path, names, letter) {
  const fits = (place, name) => PLACES[name].includes(place);
  const found = partsUnder(tree).filter(({ places, of }) => (!letter || of === letter) && names.some((name) =>
    fits(places.at(-1), name) && names.every((other) =>
      other === name || places.slice(0, -1).some((place) => fits(place, other)))));
  if (names.length > 1) return found.map(({ steps }) => steps);
  // One name means the part nearest to where the student is: in it, itself or beside it.
  for (let depth = path.length; depth >= 0; depth--) {
    const here = path.slice(0, depth);
    const near = found.filter(({ steps }) => isWithin(steps, here)
      || (depth > 0 && steps.length === depth && isWithin(steps, here.slice(0, -1))));
    if (near.length) return near.map(({ steps }) => steps);
  }
  return [];
}
