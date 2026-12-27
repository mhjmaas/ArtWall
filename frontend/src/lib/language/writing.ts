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
  /** As in "Klimt, Monet and Degas". */
  all: (names: string[]) => string;
  /** A time of the day, such as 15:40, from seconds since 1970. Rounded up, so that
   * it is not too early. */
  clockTime: (seconds: number) => string;
  /** A day such as 2027-01-01 as "1 January", in every time zone. */
  dayAndMonth: (day: string) => string;
}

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

  const number = (value: number) => numbers.format(value);
  const plural = (count: number, forms: Forms) =>
    forms[rules.select(count)] ?? forms.other;
  return {
    number,
    plural,
    counted: (count, forms) => `${number(count)} ${plural(count, forms)}`,
    either: (names) => either.format(names),
    all: (names) => all.format(names),
    clockTime: (seconds) =>
      clock.format(new Date(Math.ceil(seconds / 60) * 60_000)),
    dayAndMonth: (day) => days.format(new Date(`${day}T00:00:00Z`)),
  };
}

export const english = writingIn("en-GB");
export const dutch = writingIn("nl");
