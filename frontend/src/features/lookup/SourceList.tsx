import ContactField from "./ContactField";
import { WIKIPEDIA_ID, type Source } from "@/features/lookup/sources/api";
import type { WebSearch } from "./web/api";
import { webSearchNote } from "./web/words";
import { WIKIART_ID } from "@/features/lookup/sources/wikiArtApi";

/** What a user may want to know about a source before opening it. */
function sourceNote(source: Source): string {
  if (source.id === WIKIART_ID) {
    return source.has_key ? "Uses your keys" : "Needs your free keys";
  }
  if (source.id === WIKIPEDIA_ID) {
    return "Mainly for descriptions";
  }
  if (source.built_in) {
    return "Built in";
  }
  if (source.has_key) {
    return "Has a key";
  }
  const needsKey = `${source.search_address}${source.details_address}`.includes(
    "{key}",
  );
  return needsKey ? "Needs a key" : "Works without a key";
}

interface SourceListProps {
  sources: Source[];
  /** Null while a new source is in the form. */
  openId: string | null;
  onOpen: (source: Source | null) => void;
  onSwitch: (source: Source, enabled: boolean) => void;
  /** Null until it is loaded, or when it could not be. */
  web: WebSearch | null;
  /** Why it could not be loaded. */
  webProblem: string | null;
  webOpen: boolean;
  onOpenWeb: () => void;
  onSwitchWeb: (enabled: boolean) => void;
}

/** Every source in search order, with its switch. */
export default function SourceList({
  sources,
  openId,
  onOpen,
  onSwitch,
  web,
  webProblem,
  webOpen,
  onOpenWeb,
  onSwitchWeb,
}: SourceListProps) {
  const isOpen = (source: Source) => !webOpen && source.id === openId;
  return (
    <section className="source-card source-list label-card">
      <h1>Where details come from</h1>
      <p className="source-hint">Searched from top to bottom.</p>
      <ul>
        {sources.map((source) => (
          <li
            key={source.id}
            className="source-row"
            data-open={isOpen(source) || undefined}
          >
            <button
              type="button"
              className="source-pick"
              aria-current={isOpen(source) || undefined}
              onClick={() => onOpen(source)}
            >
              <b>{source.name}</b>
              <span>{sourceNote(source)}</span>
            </button>
            <button
              type="button"
              className="switch"
              role="switch"
              aria-checked={source.enabled}
              aria-label={`Use ${source.name}`}
              onClick={() =>
                // Without its keys, there is something to do first.
                source.id === WIKIART_ID && !source.has_key
                  ? onOpen(source)
                  : onSwitch(source, !source.enabled)
              }
            />
          </li>
        ))}
        {openId === null && !webOpen && (
          <li className="source-row" data-open>
            <p className="source-pick" aria-current>
              <b>New source</b>
              <span>Not saved yet</span>
            </p>
          </li>
        )}
      </ul>
      <button
        type="button"
        className="button w-full"
        onClick={() => onOpen(null)}
      >
        Add a source
      </button>
      <h2 className="source-last">When no source has it</h2>
      {webProblem && (
        <p role="alert" className="edit-problem">
          Web search could not be loaded. {webProblem}
        </p>
      )}
      {web && (
        <div className="source-row source-web" data-open={webOpen || undefined}>
          <button
            type="button"
            className="source-pick"
            aria-current={webOpen || undefined}
            onClick={onOpenWeb}
          >
            <b>Web search</b>
            <span>{webSearchNote(web)}</span>
          </button>
          <button
            type="button"
            className="switch"
            role="switch"
            aria-checked={web.enabled}
            aria-label="Use web search"
            onClick={() => onSwitchWeb(!web.enabled)}
          />
        </div>
      )}
      <ContactField sources={sources} />
    </section>
  );
}
