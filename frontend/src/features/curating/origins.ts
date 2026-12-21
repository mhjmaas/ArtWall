/** Telling where an artwork's values came from, as the Curator's notes do. */

import type { CompleteArtwork, Origin } from "@/lib/completeArtwork";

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

function whoGave(origin: Origin): string {
  if (origin.type === "file") {
    return "Your file";
  }
  if (origin.type === "user") {
    return "You";
  }
  return origin.type === "source" ? (origin.name ?? "A source") : "Curator";
}

/** What the Curator rewrote from a source says so, as the source has a row. */
function groupOf(origin: Origin): string {
  return origin.type === "curator" && origin.name
    ? `rewritten from ${origin.name}`
    : "";
}

/** Every origin with the values that it gave, in the order of the label. */
function originsByField(
  artwork: CompleteArtwork,
  only: (origin: Origin) => boolean = () => true,
): [string, Origin][] {
  const found: [string, Origin][] = [];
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
export function originRows(artwork: CompleteArtwork): OriginRow[] {
  return grouped(originsByField(artwork));
}

/** Only what the Curator and the sources gave, which the Curator changed. */
export function curatedRows(artwork: CompleteArtwork): OriginRow[] {
  return grouped(
    originsByField(artwork, ({ type }) => type === "source" || type === "curator"),
  );
}

function grouped(origins: [string, Origin][]): OriginRow[] {
  const grouped = new Map<string, OriginRow & { fields: string[] }>();
  for (const [field, origin] of origins) {
    const who = whoGave(origin);
    const how = groupOf(origin);
    const key = `${who}\n${how}`;
    const row = grouped.get(key) ?? { who, what: how, fields: [] };
    if (!row.fields.includes(field)) {
      row.fields.push(field);
    }
    grouped.set(key, row);
  }
  return [...grouped.values()].map(({ who, what, fields }) => {
    const named = [fields.join(", "), what].filter(Boolean).join(", ");
    return { who, what: named.charAt(0).toUpperCase() + named.slice(1) };
  });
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
