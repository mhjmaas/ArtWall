// Which of the many ways to say a message somebody has to read.

/** Without the numbers, "2 works" and "12 works" are the same form. */
const withoutNumbers = (text) => text.replace(/\d+(?:[.,:]\d+)*/gu, "#");

/** Every word, by itself and with the next one, which tells whether a text has something
 * new. */
function partsOf(text) {
  const words = withoutNumbers(text).split(/\s+/u);
  return [...words, ...words.slice(1).map((word, at) => `${words[at]} ${word}`)];
}

/** Without anything to count, some sentences have a hole, or nothing at their end. No
 * page shows them like that. */
const hasHole = (text) => /^ | $| {2}| [.,…]/u.test(text);

/** Leave out what reads like an earlier one: with one unusual thing, a text that is
 * the same but for its numbers, and with more of them, one without anything new.
 *
 * @param {{ cost: number, texts: string[] }[]} said in the languages of the texts
 */
export function differentForms(said) {
  const forms = new Set();
  const parts = new Set();
  return [...said]
    .sort((one, other) => one.cost - other.cost)
    .filter(({ cost, texts }) => {
      const isBroken = cost > 1 && texts.some(hasHole);
      if (isBroken || texts.every((text) => text === "")) {
        return false;
      }
      const form = texts.map(withoutNumbers).join("\n\n");
      const here = texts.flatMap((text, at) =>
        partsOf(text).map((part) => `${at} ${part}`),
      );
      const hasNew = here.some((part) => !parts.has(part));
      if (cost > 1 ? !hasNew : forms.has(form)) {
        return false;
      }
      forms.add(form);
      here.forEach((part) => parts.add(part));
      return true;
    });
}
