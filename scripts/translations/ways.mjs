// Ways to make a value, and putting several of them together.

/**
 * @typedef {object} Sample
 * @property {(words: object) => unknown} make the value, in the language of the words
 * @property {string} said the value in a few words
 * @property {boolean} [isAlike] whether another one shows all that this one does
 * @property {number} cost how many things about it are unusual
 * @property {string[]} how what is unusual
 */

/** More unusual things at once are not tried. */
export const MOST_UNUSUAL = 2;

/** A number that is a time, in seconds since 1970, is no count. */
export const isMoment = (value) => value > 1e9;

function described(value) {
  if (typeof value === "function") {
    return "words";
  }
  if (Array.isArray(value)) {
    return `${value.length}`;
  }
  if (value === undefined || value === null) {
    return "none";
  }
  if (value === "") {
    return "empty";
  }
  return typeof value === "object" ? JSON.stringify(value) : `${value}`;
}

export const usual = (value) => ({
  make: () => value,
  said: described(value),
  cost: 0,
  how: [],
});

/** Samples of the same value, the first of which is the usual one. Words from elsewhere
 * can be left out, because a message stays the same when those change. */
export const listed = (name, values) =>
  values.map((value, at) => ({
    make:
      typeof value === "function"
        ? (words) => (words.areLeftOut ? `{${name}}` : value(words))
        : () => value,
    /** One text says as much as another, but numbers have forms. */
    isAlike: at > 0 && typeof value === "string",
    said: described(value),
    cost: at === 0 ? 0 : 1,
    how: at === 0 ? [] : [`${name}: ${described(value)}`],
  }));

/** A list without anything in it. Many messages never get one, and read badly then, so
 * it counts as very unusual. */
export const emptyList = (name) => ({
  make: () => [],
  said: "0",
  cost: MOST_UNUSUAL,
  how: [`${name}: 0`],
});

/** Every way to put parts together with few unusual ones among them. */
export function together(parts, assemble) {
  let ways = [{ chosen: [], cost: 0 }];
  for (const samples of parts) {
    ways = ways.flatMap(({ chosen, cost }) =>
      samples
        .filter((sample) => cost + sample.cost <= MOST_UNUSUAL)
        .map((sample) => ({
          chosen: [...chosen, sample],
          cost: cost + sample.cost,
        })),
    );
  }
  return ways.map(({ chosen, cost }) => ({
    make: (words) => assemble(chosen.map(({ make }) => make(words))),
    said: chosen.map(({ said }) => said).join(", "),
    cost,
    how: chosen.flatMap(({ how }) => how),
  }));
}

export const asObject = (names) => (values) =>
  Object.fromEntries(names.map((name, at) => [name, values[at]]));

/** The same value without anything to count. */
function withZeros(value) {
  if (typeof value === "number") {
    return isMoment(value) ? value : 0;
  }
  if (Array.isArray(value)) {
    return value.map(withZeros);
  }
  return value && typeof value === "object"
    ? Object.fromEntries(
        Object.entries(value).map(([name, one]) => [name, withZeros(one)]),
      )
    : value;
}

/** Add that all numbers are 0 at once, which can have words of its own. */
export const orNothing = (samples) => [
  ...samples,
  {
    ...samples[0],
    make: (words) => withZeros(samples[0].make(words)),
    cost: MOST_UNUSUAL,
    how: ["everything: 0"],
  },
];
