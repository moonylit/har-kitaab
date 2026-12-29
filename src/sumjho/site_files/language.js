// The language of the whole app, chosen once and remembered.
//
// In the page:
//   data-ui="my books"                  the text of the element
//   data-ui-label, -alt, -content       the same for aria-label, alt and content
//   data-ui-values='{"count": 3}'       what stands in the {places} of the text
//   data-ui-own='{"english": "Rules"}'  a name that only this element has, in each language
//   <select data-language-choice>       the list to choose the language from
// In a script:
//   appLanguage.show(element, "pages count", {count: 3})   also changes with the language
//   appLanguage.text("stop")                               only the words of now
//   document "languagechosen"                              an event after every change
const appLanguage = (() => {
  const TEXTS = {{texts}};
  const NAMES = {{names}};
  const CODES = {{codes}};
  const FIRST = Object.keys(TEXTS)[0];
  // The reading page keeps its style under the same name, so both always agree.
  const KEY = "sumjho-style";
  const ATTRIBUTES = { uiLabel: "aria-label", uiAlt: "alt", uiContent: "content" };
  let now = FIRST;

  // A browser may refuse to remember. Then the choice only lasts for this page.
  function remembered() {
    try { return localStorage.getItem(KEY); } catch { return null; }
  }
  function remember() {
    try {
      localStorage.setItem(KEY, now);
    } catch { /* see above */ }
  }
  function text(name, values = {}) {
    const texts = TEXTS[now];
    const words = (values.count === 1 && texts[`${name} (one)`]) || texts[name];
    if (words === undefined) throw new Error(`No text is called "${name}"`);
    // A value can have a name of its own in each language, like a chapter.
    return words.replace(/\{(\w+)\}/g, (slot, key) => ownIn(values[key]) ?? slot);
  }
  const ownIn = (value) => (typeof value === "object" && value ? value[now] ?? value.printed : value);
  const valuesOf = (element) => JSON.parse(element.dataset.uiValues ?? "{}");
  function fill(element) {
    const { ui, uiOwn } = element.dataset;
    // Set only if it changes, or a screen reader would say a message again.
    const say = (words) => { if (element.textContent !== words) element.textContent = words; };
    if (ui) say(text(ui, valuesOf(element)));
    if (uiOwn) {
      const own = JSON.parse(uiOwn);
      say(ownIn(own));
      // A name in another language keeps the voice of that language.
      if (own.lang) element.lang = own[now] ? codeOf() : own.lang;
    }
    for (const [key, attribute] of Object.entries(ATTRIBUTES)) {
      const name = element.dataset[key];
      if (name) element.setAttribute(attribute, text(name, valuesOf(element)));
    }
  }
  const codeOf = () => CODES[now];
  const ASKS = "[data-ui], [data-ui-own], [data-ui-label], [data-ui-alt], [data-ui-content]";
  function showAll() {
    document.documentElement.lang = codeOf();
    document.querySelectorAll(ASKS).forEach(fill);
    document.querySelectorAll("[data-language-choice]").forEach((choice) => {
      if (!choice.length) choice.append(...Object.keys(TEXTS).map(optionFor));
      choice.value = now;
    });
    document.dispatchEvent(new Event("languagechosen"));
  }
  function optionFor(name) {
    const option = new Option(NAMES[name], name);
    option.lang = CODES[name];
    return option;
  }
  function use(name) {
    now = TEXTS[name] ? name : FIRST;
    showAll();
  }
  function show(element, name, values = {}) {
    if (name) element.dataset.ui = name;
    else delete element.dataset.ui;
    element.dataset.uiValues = JSON.stringify(values);
    if (name) fill(element);
    else element.textContent = "";
  }
  // Names that the server gives in more than one language.
  function showOwn(element, names) {
    element.dataset.uiOwn = JSON.stringify(names);
    fill(element);
  }

  document.addEventListener("change", ({ target }) => {
    if (!target.matches("[data-language-choice]")) return;
    use(target.value);
    remember();
  });
  // Coming back from a book, or after a change in another tab, the page follows.
  window.addEventListener("pageshow", ({ persisted }) => persisted && use(remembered() ?? now));
  window.addEventListener("storage", ({ key }) => key === KEY && use(remembered() ?? now));
  use(remembered());
  return { text, show, showOwn, use, get name() { return now; }, get code() { return codeOf(); } };
})();
