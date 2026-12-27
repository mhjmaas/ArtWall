/** How a language writes numbers, times, and lists, for its messages. */

/** The forms of a word for a number. A language names those that it has, and
 * "other" is for all numbers without a form of their own. */
export type Forms = { other: string } & Partial<
  Record<Intl.LDMLPluralRule, string>
>;

export interface Writing {
  /** As in "3,902". */
  number: (value: number) => string;
  /** The form of a word that goes with a number. */
  plural: (count: number, forms: Forms) => string;
  /** A number with what is counted, as in "3,902 works". */
  counted: (count: number, forms: Forms) => string;
  /** As in "Klimt, Monet or Degas". */
  either: (names: string[]) => string;
  /** The same for any number of names, each only once. When there are more than fit, the
   * last one tells how many others there are, as in "Klimt, Monet or 4 others". */
  eitherOf: (
    names: string[],
    others: (count: string) => string,
    most?: number,
  ) => string;
  /** As in "Klimt, Monet and Degas". */
  all: (names: string[]) => string;
  /** A time of the day, such as 15:40, from seconds since 1970. Rounded up, so that
   * it is not too early. */
  clockTime: (seconds: number) => string;
  /** How long ago something was, as in "12 minutes ago" and "yesterday". */
  ago: (count: number, unit: "day" | "hour" | "minute") => string;
  /** A day such as 2027-01-01 as "1 January", in every time zone. */
  dayAndMonth: (day: string) => string;
}

/** How many names fit in a heading, with the one that stands for the others. */
const MOST_NAMES = 3;

function writingIn(locale: string): Writing {
  const numbers = new Intl.NumberFormat(locale);
  const rules = new Intl.PluralRules(locale);
  const either = new Intl.ListFormat(locale, { type: "disjunction" });
  const all = new Intl.ListFormat(locale, { type: "conjunction" });
  const clock = new Intl.DateTimeFormat(locale, {
    hour: "2-digit",
    minute: "2-digit",
  });
  const days = new Intl.DateTimeFormat(locale, {
    day: "numeric",
    month: "long",
    timeZone: "UTC",
  });

  const past = new Intl.RelativeTimeFormat(locale, { numeric: "auto" });

  const number = (value: number) => numbers.format(value);
  const plural = (count: number, forms: Forms) =>
    forms[rules.select(count)] ?? forms.other;
  return {
    number,
    plural,
    counted: (count, forms) => `${number(count)} ${plural(count, forms)}`,
    either: (names) => either.format(names),
    eitherOf: (names, others, most = MOST_NAMES) => {
      const different = [...new Set(names)];
      const left = different.length - most + 1;
      return either.format(
        left > 1
          ? [...different.slice(0, most - 1), others(number(left))]
          : different,
      );
    },
    all: (names) => all.format(names),
    clockTime: (seconds) =>
      clock.format(new Date(Math.ceil(seconds / 60) * 60_000)),
    ago: (count, unit) => past.format(-count, unit),
    dayAndMonth: (day) => days.format(new Date(`${day}T00:00:00Z`)),
  };
}

/** Names come from everywhere, so they have one order in every language. */
export const compareNames = new Intl.Collator("en-GB", {
  numeric: true,
  sensitivity: "base",
}).compare;

export const english = writingIn("en-GB");
export const dutch = writingIn("nl");
