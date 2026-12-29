/** The sources that Artwall comes with and that Dutch writes with an article. One that
 * a user added keeps its bare name, because nobody knows its gender. */
const WITH_HET = [
  "Art Institute of Chicago",
  "Cleveland Museum of Art",
  "Rijksmuseum",
];

/** As in "van het Rijksmuseum". */
export function named(source: string): string {
  if (!source) {
    return "deze bron";
  }
  return WITH_HET.includes(source) ? `het ${source}` : source;
}

/** The same at the start of a sentence, as in "Het Rijksmuseum heeft het druk". */
export function opening(source: string): string {
  if (!source) {
    return "Deze bron";
  }
  return WITH_HET.includes(source) ? `Het ${source}` : source;
}

/** Where the Curator searched or read, as in "in het Rijksmuseum" and "op Wikipedia". */
export const inside = (source: string) =>
  source === "Wikipedia" ? "op Wikipedia" : `in ${named(source)}`;
