// Values to try a message with, from the types of its values.

import { BY_MESSAGE, BY_NAME } from "./examples.mjs";
import {
  asObject,
  emptyList,
  isMoment,
  listed,
  MOST_UNUSUAL,
  orNothing,
  together,
  usual,
} from "./ways.mjs";

/** @typedef {import("./ways.mjs").Sample} Sample */

/**
 * @typedef {object} Spot where a value is
 * @property {string} place the message
 * @property {string[]} path the names that lead to the value
 * @property {string} [kind] what tells the choices of an object apart, as "tag" does
 */

/** The longest list. */
const MOST_IN_LIST = 5;
/** How deep objects are looked into, because a type can have itself in it. */
const DEEPEST = 4;
/** How many there are of each thing in a message, so that no two look the same. */
const USUAL_COUNTS = [12, 30, 48, 75, 96, 120];

export class Samples {
  /**
   * @param ts the TypeScript compiler
   * @param checker what knows the types of the messages
   * @param {number[]} counts one number at least for each form of the languages
   */
  constructor(ts, checker, counts) {
    this.ts = ts;
    this.checker = checker;
    this.counts = counts;
    this.startMessage();
  }

  /** Forget the examples of another message. */
  startMessage() {
    /** The value that has each text, by its path. */
    this.textOwners = new Map();
    /** The paths of all counts. */
    this.countPaths = [];
  }

  /** Lists of arguments for a message, from the types of its parameters.
   * @returns {Sample[]} */
  ofArguments(place, parameters) {
    this.startMessage();
    const parts = parameters.map((parameter) =>
      this.ofSymbol({ place, path: [] }, parameter),
    );
    return orNothing(together(parts, (values) => values));
  }

  /** The values of a code, from its example in codes.json.
   * @returns {Sample[]} */
  ofCode(place, values) {
    const names = Object.keys(values);
    const parts = names.map((name) => {
      const known =
        BY_MESSAGE[place]?.[name] ??
        (Array.isArray(values[name]) ? BY_NAME[name] : undefined);
      return known ? listed(name, known) : this.ofExample(name, values[name]);
    });
    return orNothing(together(parts, asObject(names)));
  }

  ofExample(name, value) {
    if (typeof value === "number") {
      return this.ofNumber(name, value);
    }
    if (Array.isArray(value)) {
      return [...listed(name, [value, [...value, ...value]]), emptyList(name)];
    }
    // Why something could not be done is a code itself.
    const isCode = value !== null && typeof value === "object" && "code" in value;
    return listed(name, [isCode ? (words) => words.code(value) : value]);
  }

  ofNumber(name, value) {
    const others = this.counts.filter((other) => other !== value);
    return listed(name, isMoment(value) ? [value] : [value, ...others]);
  }

  ofSymbol(spot, symbol) {
    const type = this.checker.getTypeOfSymbol(symbol);
    return this.ofType({ ...spot, path: [...spot.path, symbol.name] }, type);
  }

  /** Another number for each count, or a message that swaps two of them looks right. */
  countAt({ path }) {
    const spot = path.join(".");
    if (!this.countPaths.includes(spot)) {
      this.countPaths.push(spot);
    }
    return USUAL_COUNTS[this.countPaths.indexOf(spot) % USUAL_COUNTS.length];
  }

  /** The same for texts: a second value with this one gets it as "Evening 2". */
  textAt({ path }, text) {
    if (typeof text !== "string" || text === "") {
      return text;
    }
    const spot = path.join(".");
    for (let number = 1; ; number += 1) {
      const own = number === 1 ? text : `${text} ${number}`;
      const owner = this.textOwners.get(own) ?? spot;
      if (owner === spot) {
        this.textOwners.set(own, spot);
        return own;
      }
    }
  }

  ofType(spot, type) {
    const { ts, checker } = this;
    const name = spot.path.at(-1);
    const is = (flag) => (type.flags & flag) !== 0;
    if (type.isUnion()) {
      return this.ofUnion(spot, type);
    }
    if (type.isLiteral()) {
      return [usual(type.value)];
    }
    if (is(ts.TypeFlags.BooleanLiteral)) {
      return [usual(checker.typeToString(type) === "true")];
    }
    if (is(ts.TypeFlags.Null)) {
      return [usual(null)];
    }
    if (is(ts.TypeFlags.Undefined)) {
      return [usual(undefined)];
    }
    const known = this.knownFor(spot, type);
    if (known) {
      const samples = listed(name, known.map((one) => this.textAt(spot, one)));
      return checker.isArrayType(type) ? [...samples, emptyList(name)] : samples;
    }
    if (is(ts.TypeFlags.Number)) {
      return this.ofNumber(name, this.countAt(spot));
    }
    if (is(ts.TypeFlags.String)) {
      return [usual(this.textAt(spot, `{${name}}`))];
    }
    if (type.getCallSignatures().length > 0) {
      // It makes a link or small words of a part of the message.
      return [usual((part) => part)];
    }
    if (checker.isTupleType(type)) {
      const parts = checker
        .getTypeArguments(type)
        .map((part, at) =>
          this.ofType(
            { ...spot, path: [...spot.path, `${name} ${at + 1}`] },
            part,
          ),
        );
      return together(parts, (values) => values);
    }
    if (checker.isArrayType(type)) {
      return this.ofList(spot, type);
    }
    const properties =
      spot.path.length > DEEPEST ? [] : checker.getPropertiesOfType(type);
    const kind = properties
      .map((property) => checker.getTypeOfSymbol(property))
      .find((one) => one.isStringLiteral())?.value;
    return together(
      properties.map((property) => this.ofSymbol({ ...spot, kind }, property)),
      asObject(properties.map((property) => property.name)),
    );
  }

  /** The better examples, unless another kind of value has this name here. */
  knownFor({ place, path, kind }, type) {
    const name = path.at(-1);
    const known =
      BY_MESSAGE[place]?.[name] ?? BY_NAME[`${kind} ${name}`] ?? BY_NAME[name];
    const { TypeFlags } = this.ts;
    const [first] = known ?? [];
    const isOfType =
      (type.flags & TypeFlags.Number) !== 0
        ? typeof first === "number"
        : (type.flags & TypeFlags.String) !== 0
          ? typeof first === "string" || typeof first === "function"
          : Array.isArray(first) && this.checker.isArrayType(type);
    return isOfType ? known : undefined;
  }

  /** Every choice, with what is there before what is not, and else by name, because the
   * compiler has them in an order that changes with other files. */
  ofUnion(spot, type) {
    const name = spot.path.at(-1);
    const said = (one) => this.checker.typeToString(one);
    const last = ["false", "null", "undefined"];
    return [...type.types]
      .sort(
        (one, other) =>
          last.indexOf(said(one)) - last.indexOf(said(other)) ||
          (said(one) < said(other) ? -1 : 1),
      )
      .flatMap((one, at) =>
        this.ofType(spot, one).map((sample) =>
          at === 0
            ? sample
            : {
                ...sample,
                cost: Math.max(1, sample.cost),
                how: [`${name}: ${sample.said}`],
              },
        ),
      );
  }

  /** Two things, each kind by itself, and a lot of them. */
  ofList(spot, type) {
    const name = spot.path.at(-1);
    const [element] = this.checker.getTypeArguments(type);
    const ones = this.ofType(spot, element);
    const all = (samples) => (words) => samples.map(({ make }) => make(words));
    const two = ones.slice(0, 2);
    const many = ones
      .filter(({ cost }) => cost < MOST_UNUSUAL)
      .slice(0, MOST_IN_LIST);
    return [
      { make: all(two), said: `${two.length}`, cost: 0, how: [] },
      ...ones.filter(({ isAlike }) => !isAlike).map((one) => ({
        make: all([one]),
        said: one.said,
        cost: Math.max(1, one.cost),
        how: [`${name}: only ${one.said}`],
      })),
      ...(many.length > two.length
        ? [
            {
              make: all(many),
              said: `${many.length}`,
              cost: 1,
              how: [`${name}: ${many.length}`],
            },
          ]
        : []),
      emptyList(name),
    ];
  }
}
