/** The periods that filter and group works, each a code of the server with its years. */

/** Every year before one, every year from one on, or those from one to another. */
export type Period =
  | { before: number }
  | { from: number }
  | { from: number; to: number };

/** Stands for works without a year. */
export const NO_YEAR = "no-year";

/** Read the years of a code. Null for works without a year, and undefined for what is
 * no period. */
export function periodOf(code: string): Period | null | undefined {
  if (code === NO_YEAR) {
    return null;
  }
  const [, before, since, from, to] =
    /^(?:before-(\d+)|from-(\d+)|(\d+)-(\d+))$/.exec(code) ?? [];
  if (before) {
    return { before: Number(before) };
  }
  if (since) {
    return { from: Number(since) };
  }
  return from && to ? { from: Number(from), to: Number(to) } : undefined;
}

const spanOf = (from: number, years: number) => `${from}-${from + years - 1}`;

/** The codes of the periods by the words that addresses had for them before. Those work
 * for good, so none of them ever goes. The server has the same ones. */
const OLD_PERIODS = new Map([
  ["Before 1600", "before-1600"],
  ["1600s", spanOf(1600, 100)],
  ["1700s", spanOf(1700, 100)],
  ["1800 to 1849", spanOf(1800, 50)],
  ...Array.from({ length: 10 }, (_, index): [string, string] => {
    const decade = 1850 + index * 10;
    return [`${decade}s`, spanOf(decade, 10)];
  }),
  ["1950 and later", "from-1950"],
  ["Year unknown", NO_YEAR],
]);

/** Read the period in an address, also in an old one. Nothing for what is none. */
export function periodsInAddress(value: string): string[] {
  const code = OLD_PERIODS.get(value) ?? value;
  return periodOf(code) === undefined ? [] : [code];
}

/** Order periods by time, with works without a year at the end. */
export function byTime(one: Period | null, other: Period | null): number {
  const start = (period: Period | null) => {
    if (!period) {
      return Infinity;
    }
    return "before" in period ? -Infinity : period.from;
  };
  const [first, second] = [start(one), start(other)];
  return first === second ? 0 : first < second ? -1 : 1;
}
