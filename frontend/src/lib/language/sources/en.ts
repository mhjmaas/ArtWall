/** Metadata sources inside sentences, by the names that they have in Artwall. One that
 * is still being set up has none. */

/** As in "The keys of WikiArt". */
export const named = (source: string) => source || "this source";

/** As in "Museum is busy", where the sentence starts with it. */
export const opening = (source: string) => source || "This source";
