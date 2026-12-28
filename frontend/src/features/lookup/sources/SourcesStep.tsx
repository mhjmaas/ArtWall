import { useState } from "react";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { reasonOf } from "@/lib/requestErrors";
import type { Source } from "./api";
import { useSourceList } from "@/features/lookup/sources/hooks/useSourceList";
import { useWebSearch } from "@/features/lookup/web/useWebSearch";
import ConnectionFields from "@/features/lookup/web/ConnectionFields";
import { isConnected } from "@/features/lookup/web/api";
import { messages as webMessages } from "@/features/lookup/web/messages";
import { engineInUse } from "@/features/lookup/web/words";
import { messages, type SourceWords } from "./messages";
import { WIKIART_ID } from "./wikiArtApi";
import { SourcesProblem } from "./SourcesOverview";
import Switch from "./Switch";
import WikiArtKeys from "./WikiArtKeys";

function aboutOf({ id, has_key }: Source, words: SourceWords): string {
  return id === WIKIART_ID
    ? words.wikiArtInSetup(has_key)
    : (words.goodForInSetup[id] ?? words.goodFor[id] ?? words.addedByYou);
}

/** Web search, which only the Curator uses. It is off until the user adds it. */
function WebSearchChoice() {
  const words = useMessages(webMessages);
  const shared = useMessages(sharedMessages);
  const { web, loadError, connection, setEnabled, error } = useWebSearch();
  const [adding, setAdding] = useState(false);
  if (!web) {
    return loadError ? (
      <li>
        <p role="alert" className="edit-problem">
          {words.notLoaded(reasonOf(loadError, shared))}
        </p>
      </li>
    ) : null;
  }
  return (
    <li>
      <div className="source-choice">
        <span>
          <b>{words.title}</b>
          <small>{words.noteInSetup(engineInUse(web))}</small>
        </span>
        {isConnected(web) ? (
          <Switch label={words.use} on={web.enabled} onChange={setEnabled} />
        ) : (
          !adding && (
            <button
              type="button"
              className="button"
              onClick={() => setAdding(true)}
            >
              {words.add}
            </button>
          )
        )}
      </div>
      {adding && <ConnectionFields web={web} connection={connection} />}
      {error && (
        <p role="alert" className="edit-problem">
          {error}
        </p>
      )}
    </li>
  );
}

/** Which sources to search, as a step of the first-time setup: a switch for each,
 * and the keys of the one that needs them. */
export default function SourcesStep({
  hasCurator,
}: {
  /** The Curator has a model, so it searches them too. */
  hasCurator: boolean;
}) {
  const words = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const { list, loadError, reload, notSwitched, replace, setEnabled } =
    useSourceList();
  const [adding, setAdding] = useState(false);
  if (loadError) {
    return (
      <SourcesProblem error={loadError} onRetry={reload} />
    );
  }
  if (!list) {
    return <p role="status">{words.loading}</p>;
  }
  return (
    <>
      <ul className="source-choices" aria-label={words.list}>
        {list.map((source) => {
          const isWikiArt = source.id === WIKIART_ID;
          return (
            <li key={source.id}>
              <div className="source-choice">
                <span>
                  <b>{source.name}</b>
                  <small>{aboutOf(source, words)}</small>
                </span>
                {!isWikiArt || source.has_key ? (
                  <Switch
                    label={words.use(source.name)}
                    on={source.enabled}
                    onChange={(on) => setEnabled(source, on)}
                  />
                ) : (
                  !adding && (
                    <button
                      type="button"
                      className="button"
                      onClick={() => setAdding(true)}
                    >
                      {words.keys.add}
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
        {hasCurator && <WebSearchChoice />}
      </ul>
      {notSwitched && (
        <p role="alert" className="edit-problem">
          {words.notSwitched(
            notSwitched.source.name,
            reasonOf(notSwitched.reason, shared),
          )}
        </p>
      )}
    </>
  );
}
