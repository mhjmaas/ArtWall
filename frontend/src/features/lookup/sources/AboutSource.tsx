import {
  RIJKSMUSEUM_ID,
  WIKIPEDIA_ID,
  type Source,
} from "./api";
import { WIKIART_ID } from "./wikiArtApi";

/** What the sources that Artwall starts with are good for. */
const LINES: Partial<Record<string, string>> = {
  wikidata: "Art from museums all over the world",
  "art-institute-of-chicago": "Its own collection, with descriptions",
  "the-met": "Its own collection",
  "cleveland-museum-of-art": "Its own collection, with descriptions",
  [RIJKSMUSEUM_ID]: "Its own collection, with descriptions",
  [WIKIART_ID]: "Well-known artists, with styles",
  [WIKIPEDIA_ID]: "What it says about well-known works",
};

/** The same in a line, for the overview. */
export const lineAbout = ({ id }: Source): string =>
  LINES[id] ?? "Added by you";

/** What a source is, and what Artwall reads there. */
export default function AboutSource({ source }: { source: Source }) {
  switch (source.id) {
    case WIKIART_ID:
      return (
        <p className="source-about">
          Built in and free, but it asks for two keys of your own. Artwall reads
          titles, artists, years, styles, tags and descriptions from WikiArt,
          and keeps a link to the page it used.
        </p>
      );
    case WIKIPEDIA_ID:
      return (
        <>
          <p className="source-about">
            Built in and free, and mainly there for more accurate descriptions.
            Once a work is found in another source, the Curator reads what
            Wikipedia says about it and writes a short description from that,
            with a link to the article.
          </p>
          <p className="source-about">
            Many well-known works have an article, but most others do not. The
            Curator searches Wikipedia for a work itself only when no other
            source has it. Artwall asks Wikipedia no more often than it may ask
            Wikidata.
          </p>
        </>
      );
    case RIJKSMUSEUM_ID:
      return (
        <p className="source-about">
          Built in and free, so there is nothing to set up. Artwall reads
          titles, artists, years, tags, descriptions and pictures from the
          museum’s own collection, and keeps a link to the page it used. Many
          lesser-known works only have a title and description in Dutch.
        </p>
      );
  }
  if (source.built_in) {
    return (
      <p className="source-about">
        Built in and free, so there is nothing to set up. Artwall knows how to
        read titles, artists, years, styles and pictures from {source.name}, and
        keeps a link to the page it used.
      </p>
    );
  }
  return (
    <p className="source-about">
      {source.known
        ? `Free, and without a key. Artwall reads titles, artists, years${source.fields.description ? ", descriptions" : ""} and pictures from the museum’s own collection, and keeps a link to the page it used.`
        : "You added this one. Artwall searches it with the others, and keeps a link to the page it used."}
    </p>
  );
}
