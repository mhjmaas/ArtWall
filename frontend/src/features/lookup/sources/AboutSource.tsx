import { useMessages } from "@/hooks/useMessages";
import { RIJKSMUSEUM_ID, WIKIPEDIA_ID, type Source } from "./api";
import { messages, type SourceWords } from "./messages";
import { WIKIART_ID } from "./wikiArtApi";

/** What there is to say about a source, in paragraphs. */
function paragraphsFor(
  { id, name, built_in, known, fields }: Source,
  { about }: SourceWords,
): string[] {
  switch (id) {
    case WIKIART_ID:
      return [about.wikiArt];
    case WIKIPEDIA_ID:
      return about.wikipedia;
    case RIJKSMUSEUM_ID:
      return [about.rijksmuseum];
  }
  if (built_in) {
    return [about.builtIn(name)];
  }
  return [known ? about.museum(fields.description !== "") : about.yours];
}

/** What a source is, and what Artwall reads there. */
export default function AboutSource({ source }: { source: Source }) {
  const words = useMessages(messages);
  return paragraphsFor(source, words).map((paragraph) => (
    <p key={paragraph} className="source-about">
      {paragraph}
    </p>
  ));
}
