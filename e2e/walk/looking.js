/* Read what the page says, and measure how that fits. Runs in the page. The names are
   the attributes that have words too. */
(names) => {
  const BUTTONS = "button, .button, summary, [role=button], [role=tab], label";
  /* The word beside the arrow back, which goes on purpose where a phone has no room. */
  const MAY_GO = ".ledge-back-word";
  const SLACK = 1.5;
  const language = document.documentElement.lang;

  /* An element keeps its number when the page changes its language, also in a list that
     then has another order. One that is made anew is known by the way to it. */
  window.walkNumbers ??= new WeakMap();
  // Another one after a load, so that no two elements ever have the same number.
  window.walkCount ??= Math.floor(Math.random() * 1e12);
  const placeOf = (element) => {
    if (!window.walkNumbers.has(element)) {
      window.walkNumbers.set(element, String(++window.walkCount));
    }
    const steps = [];
    for (let one = element; one !== document.body && one; one = one.parentElement) {
      steps.unshift([...one.parentElement.children].indexOf(one));
    }
    return [window.walkNumbers.get(element), steps.join("/")];
  };
  /* A text that tells its own language is one of the art, and not of the interface. */
  const isOfInterface = (element) =>
    !element.closest("script, style, noscript") &&
    (element.closest("[lang]")?.lang ?? language) === language;
  const isShown = (element) =>
    element.checkVisibility({ visibilityProperty: true, opacityProperty: true });
  const tidy = (text) => text.trim().replace(/\s+/g, " ");

  const texts = [document.title];
  const nodes = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const node = walker.currentNode;
    if (node.data.trim() && isOfInterface(node.parentElement)) {
      nodes.push(node);
      texts.push(node.data);
    }
  }
  for (const element of document.body.querySelectorAll("*")) {
    if (isOfInterface(element)) {
      texts.push(...names.map((name) => element.getAttribute(name) ?? ""));
    }
  }

  /* What a field starts with. What was typed in it is in nobody's language. */
  const values = [...document.body.querySelectorAll("textarea, input:not([type])," +
    " input[type=text], input[type=search]")].filter((field) =>
    isOfInterface(field) && !window.walkTyped?.has(field)).map(({ value }) => value);

  const linesOf = (node) => {
    const range = document.createRange();
    range.selectNodeContents(node);
    return [...range.getClientRects()].filter(({ width }) => width > 1);
  };

  /* Only for screen readers, or in something that is closed. */
  const isHidden = (element) => {
    if (element.closest(MAY_GO)) return true;
    for (let one = element; one; one = one.parentElement) {
      const { width, height } = one.getBoundingClientRect();
      const clips = getComputedStyle(one).overflow !== "visible";
      if (clips && (width <= 2 || height <= 2)) return true;
    }
    return !isShown(element);
  };

  /* What hides a part of the text: the text itself where nothing helps, or the part of
     the page that has to be scrolled sideways for it. The tab that is open has to be in
     view by itself. */
  const whatCuts = (node) => {
    const parent = node.parentElement;
    const lines = linesOf(node);
    const own = getComputedStyle(parent);
    if (["hidden", "clip"].includes(own.overflowX) && own.display !== "inline" &&
      parent.scrollWidth > parent.clientWidth + 1) return parent;
    let [across, down] = [true, true];
    for (let one = parent; one !== document.body && one; one = one.parentElement) {
      const { overflowX, overflowY, position } = getComputedStyle(one);
      const box = one.getBoundingClientRect();
      const isButton = one.matches(BUTTONS);
      const scrolls = ["auto", "scroll"].includes(overflowX);
      if (across && (isButton || overflowX !== "visible") &&
        lines.some(({ left, right }) =>
          left < box.left - SLACK || right > box.right + SLACK)) {
        return scrolls && !parent.closest("[aria-selected=true]") ? one : parent;
      }
      if (down && (isButton || ["hidden", "clip"].includes(overflowY)) &&
        lines.some(({ top, bottom }) =>
          (top + bottom) / 2 > box.bottom || (top + bottom) / 2 < box.top)) return parent;
      if (scrolls) across = false;
      if (["auto", "scroll"].includes(overflowY)) down = false;
      if (position === "fixed") break;
    }
    return across && lines.some(({ left, right }) =>
      left < -SLACK || right > innerWidth + SLACK) ? parent : null;
  };

  /* The words in a field that the page does not lay out as text. */
  const isCutInField = (field, text) => {
    const style = getComputedStyle(field);
    const ink = document.createElement("canvas").getContext("2d");
    ink.font = style.font;
    ink.letterSpacing = style.letterSpacing;
    // Chromium leaves the padding out of the clientWidth of an input.
    const around = ["paddingLeft", "paddingRight", "borderLeftWidth", "borderRightWidth"];
    const room = around.reduce((left, side) => left - parseFloat(style[side]),
      field.getBoundingClientRect().width);
    return ink.measureText(text).width > room + SLACK;
  };

  const cut = [];
  for (const node of nodes) {
    const parent = node.parentElement;
    const by = !parent.closest("select") && !isHidden(parent) && whatCuts(node);
    if (by) cut.push([placeOf(by), tidy(node.data)]);
  }
  for (const field of document.querySelectorAll("input, select")) {
    const text = field.matches("select")
      ? field.selectedOptions[0]?.text
      : !field.value && field.placeholder;
    if (text && !isHidden(field) && isCutInField(field, text)) {
      cut.push([placeOf(field), tidy(text)]);
    }
  }

  const buttons = [];
  for (const button of document.querySelectorAll(BUTTONS)) {
    if (isHidden(button)) continue;
    const inside = nodes.filter((node) =>
      button.contains(node) && !isHidden(node.parentElement));
    const middles = inside.flatMap(linesOf)
      .map(({ top, bottom }) => (top + bottom) / 2).sort((one, two) => one - two);
    const lines = middles.filter((middle, at) => !at || middle - middles[at - 1] > 6);
    // A smaller line that stands below the name is no word that did not fit.
    const below = new Set(inside.map(({ parentElement }) => parentElement)
      .filter((part) => part.matches("small") && part.previousElementSibling &&
        getComputedStyle(part).display === "block"));
    if (lines.length) {
      buttons.push([placeOf(button), tidy(inside.map(({ data }) => data).join(" ")),
        Math.max(1, lines.length - below.size)]);
    }
  }
  const told = (all) =>
    [...new Set(all.map(tidy))].filter((text) => /\p{L}/u.test(text));
  return {
    texts: told(texts),
    values: told(values),
    cut,
    buttons,
  };
}
