import { english } from "@/lib/language/writing";
import type { FileNames } from "./api";

const { number, plural } = english;

export const en = {
  name: "Read the artist, title and year from file names",
  reading: "Reading the names…",
  notLoaded: (why: string) =>
    `Artwall could not tell whether it reads file names. ${why}`,
  notChanged: (why: string) => `This could not be changed. ${why}`,
  /** How many pictures it is about, with one of their names, and what to know before it
   * is switched on or off. */
  detail: ({ pictures, named, example, read }: FileNames) => {
    const have = plural(named, { one: "has a name", other: "have names" });
    const names = example
      ? `${number(named)} of your ${number(pictures)} pictures ${have} like “${example}”.`
      : "For names like “Gustav Klimt - The Kiss (1908).jpg”. None of your pictures has one yet.";
    const wins = `${names} What you fill in yourself always wins.`;
    return read ? `${wins} Switching this off keeps what was read.` : wins;
  },
};
