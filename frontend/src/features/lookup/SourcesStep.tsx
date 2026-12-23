import { useState } from "react";
import type { Source } from "./sourceApi";
import { useSourceList } from "./useSourceList";
import { WIKIART_ID } from "./wikiArtApi";
import WikiArtKeys from "./WikiArtKeys";

/** What the sources that Artwall starts with have. */
const ABOUT: Partial<Record<string, string>> = {
  wikidata: "Art from museums all over the world",
  "art-institute-of-chicago": "Its own collection, often with a description",
  "the-met": "Its own collection",
  "cleveland-museum-of-art": "Its own collection, often with a description",
  rijksmuseum: "Its own collection, often with a description",
  wikipedia: "Mainly for more accurate descriptions of well-known works",
};

function aboutOf(source: Source): string {
  if (source.id === WIKIART_ID) {
    return `Well-known artists, with styles. ${source.has_key ? "Uses your keys" : "Needs free keys"}`;
  }
  return ABOUT[source.id] ?? "Added by you";
}

/** Which sources to search, as a step of the first-time setup: a switch for each,
 * and the keys of the one that needs them. */
export default function SourcesStep({
  hasCurator,
}: {
  /** The Curator has a model, so it searches them too. */
  hasCurator: boolean;
}) {
  const { list, loadError, reload, error, replace, setEnabled } =
    useSourceList();
  const [adding, setAdding] = useState(false);
  if (loadError) {
    return (
      <>
        <p role="alert" className="edit-problem">
          The sources could not be loaded. {loadError}
        </p>
        <button type="button" className="text-link" onClick={reload}>
          Try again
        </button>
      </>
    );
  }
  if (!list) {
    return <p role="status">Loading sources…</p>;
  }
  return (
    <>
      <ul className="source-choices" aria-label="Sources">
        {list.map((source) => {
          const isWikiArt = source.id === WIKIART_ID;
          return (
            <li key={source.id}>
              <div className="source-choice">
                <span>
                  <b>{source.name}</b>
                  <small>{aboutOf(source)}</small>
                </span>
                {!isWikiArt || source.has_key ? (
                  <button
                    type="button"
                    className="switch"
                    role="switch"
                    aria-checked={source.enabled}
                    aria-label={`Use ${source.name}`}
                    onClick={() => setEnabled(source, !source.enabled)}
                  />
                ) : (
                  !adding && (
                    <button
                      type="button"
                      className="button"
                      onClick={() => setAdding(true)}
                    >
                      Add WikiArt
                    </button>
                  )
                )}
              </div>
              {isWikiArt && adding && (
                <WikiArtKeys
                  source={source}
                  hasCurator={hasCurator}
                  onChanged={replace}
                />
              )}
            </li>
          );
        })}
      </ul>
      {error && (
        <p role="alert" className="edit-problem">
          {error}
        </p>
      )}
    </>
  );
}
