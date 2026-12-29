/** How a language writes numbers, times, and lists, for its messages. */

/** The forms of a word for a number. A language names those that it has, and
 * "other" is for all numbers without a form of their own. */
export type Forms = { other: string } & Partial<
  Record<Intl.LDMLPluralRule, string>
>;

/** A heading with what to do about it, as words for one thing that went wrong. */
export interface WordsWithTitle {
  title: string;
  /** Empty when there is none. */
  advice: string;
  /** Said softly after the advice. */
  note?: string;
  /** All of it, for where there is no heading. */
  sentence: string;
}

export interface Writing {
  /** Words with a heading, also when there is nothing to do about it. Without a sentence
   * of their own, that is the title and then the advice. */
  titled: (
    words: Omit<WordsWithTitle, "sentence" | "advice"> &
      Partial<WordsWithTitle>,
  ) => WordsWithTitle;
  /** As in "3,902". */
  number: (value: number) => string;
  /** With one digit behind the point, as in "2.0". */
  decimal: (value: number) => string;
  /** The form of a word that goes with a number. */
  plural: (count: number, forms: Forms) => string;
  /** A number with what is counted, as in "3,902 works". */
  counted: (count: number, forms: Forms) => string;
  /** The same for several things, without those that there are none of, as in
   * "3 works and 1 copy". */
  allCounted: (...things: [count: number, forms: Forms][]) => string;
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
  /** A day and a time such as "28 Dec 2026, 15:40", from seconds since 1970. */
  dateAndTime: (seconds: number) => string;
  /** The same moment more briefly: only "15:40" when it is today, and else "28 Dec
   * 15:40". */
  dayAndTime: (seconds: number) => string;
  /** As in "3.42 MB". */
  fileSize: (bytes: number) => string;
  /** How long something takes, as in "30 seconds" and "2 minutes", rounded up. */
  duration: (seconds: number) => string;
  /** How long something may take, as it was set, so without rounding: "0.5 seconds" and
   * "10 minutes". */
  timeLimit: (seconds: number) => string;
  /** How long ago something was, as in "12 minutes ago" and "yesterday". */
  ago: (count: number, unit: "day" | "hour" | "minute") => string;
  /** A day such as 2027-01-01 as "1 January", in every time zone. */
  dayAndMonth: (day: string) => string;
  /** What a language is called, by its code: "Dutch" for nl. */
  languageName: (code: string) => string;
}

const SIZE_UNITS = ["B", "KB", "MB", "GB", "TB"];

/** How many names fit in a heading, with the one that stands for the others. */
const MOST_NAMES = 3;

function writingIn(locale: string): Writing {
  const numbers = new Intl.NumberFormat(locale);
  const decimals = new Intl.NumberFormat(locale, {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  });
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

  const shortDays = new Intl.DateTimeFormat(locale, {
    day: "numeric",
    month: "short",
  });
  const moments = new Intl.DateTimeFormat(locale, {
    dateStyle: "medium",
    timeStyle: "short",
  });
  const inUnits = (unit: "minute" | "second") =>
    new Intl.NumberFormat(locale, { style: "unit", unit, unitDisplay: "long" });
  const inSeconds = inUnits("second");
  const inMinutes = inUnits("minute");
  const past = new Intl.RelativeTimeFormat(locale, { numeric: "auto" });

  const languages = new Intl.DisplayNames(locale, { type: "language" });

  const number = (value: number) => numbers.format(value);
  const plural = (count: number, forms: Forms) =>
    forms[rules.select(count)] ?? forms.other;
  const counted = (count: number, forms: Forms) =>
    `${number(count)} ${plural(count, forms)}`;
  return {
    titled: ({ advice = "", ...words }) => ({
      sentence: advice ? `${words.title}. ${advice}` : `${words.title}.`,
      ...words,
      advice,
    }),
    number,
    decimal: (value) => decimals.format(value),
    plural,
    counted,
    allCounted: (...things) =>
      all.format(
        things
          .filter(([count]) => count > 0)
          .map(([count, forms]) => counted(count, forms)),
      ),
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
    dateAndTime: (seconds) => moments.format(new Date(seconds * 1000)),
    dayAndTime: (seconds) => {
      const moment = new Date(seconds * 1000);
      const today = moment.toDateString() === new Date().toDateString();
      return today
        ? clock.format(moment)
        : `${shortDays.format(moment)} ${clock.format(moment)}`;
    },
    fileSize: (bytes) => {
      let size = bytes;
      let unit = 0;
      while (size >= 1024 && unit < SIZE_UNITS.length - 1) {
        size /= 1024;
        unit += 1;
      }
      const digits = unit === 0 ? 0 : size >= 10 ? 1 : 2;
      const written = size.toLocaleString(locale, {
        minimumFractionDigits: digits,
        maximumFractionDigits: digits,
        useGrouping: false,
      });
      return `${written} ${SIZE_UNITS[unit]}`;
    },
    duration: (seconds) => {
      const whole = Math.max(1, Math.ceil(seconds));
      return whole < 60
        ? inSeconds.format(whole)
        : inMinutes.format(Math.ceil(whole / 60));
    },
    timeLimit: (seconds) =>
      seconds < 120
        ? inSeconds.format(seconds)
        : inMinutes.format(seconds / 60),
    ago: (count, unit) => past.format(-count, unit),
    languageName: (code) => languages.of(code) ?? code,
    dayAndMonth: (day) => days.format(new Date(`${day}T00:00:00Z`)),
  };
}

/** What somebody else wrote, as the end of a sentence: with a full stop, unless it has an
 * end of its own. */
export const withFullStop = (text: string) =>
  /[.!?…]$/.test(text) ? text : `${text}.`;

export const english = writingIn("en-GB");
export const dutch = writingIn("nl");
