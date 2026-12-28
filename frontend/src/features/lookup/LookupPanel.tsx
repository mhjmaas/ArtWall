import { useId, type ReactNode, type Ref } from "react";
import { useLangOf } from "@/hooks/useLangOf";
import { useMessages } from "@/hooks/useMessages";
import { SearchIcon } from "@/components/icons";
import ResultRow from "./ResultRow";
import { isPlainLeftClick } from "@/lib/navigation/routing";
import { searchedOtherwise, type SourceAnswer } from "./lookupState";
import type { Lookup } from "./useLookup";
import { sharedMessages } from "@/lib/language/messages";
import { reasonOf } from "@/lib/requestErrors";
import { messages, type LookupWords } from "./messages";

// As many as the server takes.
const MAX_WORDS = 500;

/** Tell how the search is going, and what there is to do. */
function statusOf(
  { answers, starting, words, sourcesVisited, considered }: Lookup,
  { status, considered: aboutConsidered }: LookupWords,
): string {
  if (starting) {
    return considered ? aboutConsidered.loading : status.searching;
  }
  if (considered && answers) {
    return answers.length > 0 ? aboutConsidered.pick : aboutConsidered.nothing;
  }
  if (!answers) {
    return words.trim() ? "" : status.noWords;
  }
  if (answers.length === 0 && sourcesVisited) {
    return status.sourcesChanged;
  }
  const searching = answers.filter((one) => one.searching);
  const found = answers.some(({ results }) => results.length > 0);
  if (searching.length > 0) {
    const names = searching.map(({ name }) => name);
    return found ? status.pickMeanwhile(names) : status.searchingIn(names);
  }
  if (found) {
    return status.pick;
  }
  return answers.some(({ problem }) => !problem) ? status.nothing : "";
}

interface SourcesLinkProps {
  href: string;
  /** Null while they cannot open. */
  onOpen: (() => void) | null;
  children: ReactNode;
}

function SourcesLink({ href, onOpen, children }: SourcesLinkProps) {
  return (
    <a
      href={href}
      className="text-link"
      aria-disabled={onOpen === null}
      onClick={(event) => {
        if (isPlainLeftClick(event)) {
          event.preventDefault();
          onOpen?.();
        }
      }}
    >
      {children}
    </a>
  );
}

function Problem({ answer }: { answer: SourceAnswer }) {
  const words = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const why = reasonOf(answer.problem, shared);
  // A busy one says by itself how long to wait.
  return answer.busy ? (
    <p className="lookup-problem appears">{why}</p>
  ) : (
    <p className="lookup-problem appears">
      <b>{words.notSearched(answer.name)}</b> {why}
    </p>
  );
}

interface LookupPanelProps {
  lookup: Lookup;
  sourcesHref: string;
  onOpenSources: (() => void) | null;
  /** Stays in view at the foot, about the result that was picked. */
  foot?: ReactNode;
  ref?: Ref<HTMLElement>;
}

/** Searches the metadata sources, and lists what each of them found. */
export default function LookupPanel({
  lookup,
  sourcesHref,
  onOpenSources,
  foot,
  ref,
}: LookupPanelProps) {
  const words = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const langOf = useLangOf();
  const headingId = useId();
  const { answers, error, chosen } = lookup;
  const failed = answers?.filter(({ problem }) => problem !== null) ?? [];
  const results = answers?.flatMap((answer) => answer.results) ?? [];
  const status = statusOf(lookup, words);
  const searchable = lookup.words.trim() !== "";

  return (
    <section
      ref={ref}
      className="lookup-panel label-card outline-none"
      aria-labelledby={headingId}
      tabIndex={-1}
      onKeyDown={(event) => {
        // The page leaves the keys alone in a field.
        if (event.key === "Escape") {
          event.preventDefault();
          lookup.close();
        }
      }}
    >
      <div className="lookup-head">
        <h1 id={headingId}>{words.title}</h1>
        <SourcesLink href={sourcesHref} onOpen={onOpenSources}>
          {words.sources}
        </SourcesLink>
      </div>
      <form
        role="search"
        className="lookup-search"
        onSubmit={(event) => {
          event.preventDefault();
          lookup.search();
        }}
      >
        <button type="submit" aria-label={words.search} title={words.search}>
          <SearchIcon className="size-4.5" />
        </button>
        <input
          type="search"
          aria-label={words.words}
          enterKeyHint="search"
          autoComplete="off"
          maxLength={MAX_WORDS}
          value={lookup.words}
          onChange={(event) => lookup.setWords(event.target.value)}
        />
      </form>
      <div className="lookup-found">
        {/* Always there, so that a new text in it is announced. */}
        <p role="status" className="lookup-status">
          {status === words.status.nothing ? (
            <span className="appears">{status}</span>
          ) : (
            status
          )}
        </p>
        {answers?.length === 0 && !lookup.sourcesVisited && (
          <p className="lookup-problem appears">
            {words.noSource((metadataSources) => (
              <SourcesLink href={sourcesHref} onOpen={onOpenSources}>
                {metadataSources}
              </SourcesLink>
            ))}
          </p>
        )}
        <div role="alert">
          {error && (
            <p className="lookup-problem appears">
              {error.what === "sources"
                ? words.sourcesNotLoaded(reasonOf(error.reason, shared))
                : words.considered.notLoaded(reasonOf(error.reason, shared))}
            </p>
          )}
          {failed.map((answer) => (
            <Problem key={answer.id} answer={answer} />
          ))}
        </div>
        {searchable &&
          (error !== null || failed.length > 0 || lookup.sourcesVisited) && (
            <button
              type="button"
              className="text-link"
              onClick={(event) => {
                // This button goes away, so the focus moves to what it is about.
                event.currentTarget.closest("section")?.focus();
                lookup.searchAgain();
              }}
            >
              {words.searchAgain}
            </button>
          )}
        <div role="status">
          {searchedOtherwise(lookup).map((search) => (
            <p key={search.words} className="lookup-searched appears">
              {words.searchedFor(search.sources, search.words, (searched) => (
                <span lang={langOf(search.language)}>{searched}</span>
              ))}
            </p>
          ))}
        </div>
        {results.length > 0 && (
          <ul className="result-list" aria-label={words.results}>
            {results.map((result) => (
              <ResultRow
                key={result.reference}
                result={result}
                chosen={result.reference === chosen?.reference}
                onChoose={() => lookup.choose(result)}
              />
            ))}
          </ul>
        )}
      </div>
      {foot}
    </section>
  );
}
