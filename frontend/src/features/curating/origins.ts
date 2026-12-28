/** Telling where an artwork's values came from, as the Curator's notes do. */

import type { CompleteArtwork, Origin } from "@/lib/completeArtwork";
import type { CuratingWords } from "./messages";

type Words = CuratingWords["origins"];

/** Who gave some of the values, and which. */
export interface OriginRow {
  who: string;
  /** Such as "Title, artist, year". */
  what: string;
}

export interface SourceLink {
  name: string;
  link: string;
}

const SINGLE = ["title", "artist", "year", "style", "description"] as const;
const NAMES = ["tags", "collections"] as const;
export type OriginField = (typeof SINGLE)[number] | (typeof NAMES)[number];

const whoGave = (origin: Origin, words: Words): string =>
  origin.type === "source"
    ? (origin.name ?? words.unnamedSource)
    : words.who[origin.type];

/** The source from which the Curator rewrote a value, which has a row of its own. */
const rewrittenFrom = (origin: Origin): string | null =>
  (origin.type === "curator" && origin.name) || null;

/** Every origin with the values that it gave, in the order of the label. */
function originsByField(
  artwork: CompleteArtwork,
  only: (origin: Origin) => boolean = () => true,
): [OriginField, Origin][] {
  const found: [OriginField, Origin][] = [];
  for (const field of SINGLE) {
    const origin = artwork.origins[field];
    if (origin && artwork[field] !== null && only(origin)) {
      found.push([field, origin]);
    }
  }
  for (const field of NAMES) {
    for (const origin of Object.values(artwork.origins[field]).filter(only)) {
      found.push([field, origin]);
    }
  }
  return found;
}

/** Group the values by who gave them, as in "Wikidata: Title, artist, year". */
export function originRows(
  artwork: CompleteArtwork,
  words: Words,
): OriginRow[] {
  return grouped(originsByField(artwork), words);
}

/** Only what the Curator and the sources gave, which the Curator changed. */
export function curatedRows(
  artwork: CompleteArtwork,
  words: Words,
): OriginRow[] {
  return grouped(
    originsByField(artwork, ({ type }) => type === "source" || type === "curator"),
    words,
  );
}

function grouped(origins: [OriginField, Origin][], words: Words): OriginRow[] {
  const rows = new Map<
    string,
    { who: string; from: string | null; fields: OriginField[] }
  >();
  for (const [field, origin] of origins) {
    const who = whoGave(origin, words);
    const from = rewrittenFrom(origin);
    const key = `${who}\n${from ?? ""}`;
    const row = rows.get(key) ?? { who, from, fields: [] };
    if (!row.fields.includes(field)) {
      row.fields.push(field);
    }
    rows.set(key, row);
  }
  return [...rows.values()].map(({ who, from, fields }) => ({
    who,
    what: words.what(fields, from),
  }));
}

/** The pages of the sources that values came from, each once. */
export function sourceLinks(artwork: CompleteArtwork): SourceLink[] {
  const links = new Map<string, SourceLink>();
  for (const [, { name, link }] of originsByField(artwork)) {
    if (name && link && !links.has(link)) {
      links.set(link, { name, link });
    }
  }
  return [...links.values()];
}
