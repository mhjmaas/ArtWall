import { useId, type ReactNode, type Ref } from "react";
import { SearchIcon } from "@/components/icons";
import ResultRow from "./ResultRow";
import { isPlainLeftClick } from "@/lib/navigation/routing";
import type { Lookup, SourceAnswer } from "./useLookup";
import { inWords } from "./words";

const NOTHING_FOUND = "Nothing found. Try fewer words, or only the title.";
// As many as the server takes.
const MAX_WORDS = 500;

/** Tell how the search is going, and what there is to do. */
function statusOf({
  answers,
  starting,
  words,
  sourcesVisited,
  considered,
}: Lookup): string {
  if (starting) {
    return considered ? "Loading what the Curator considered…" : "Searching…";
  }
  if (considered && answers) {
    return answers.length > 0
      ? "The Curator considered these. Pick the one that matches your picture, or search again."
      : "The Curator considered nothing that is still there. Search again.";
  }
  if (!answers) {
    return words.trim() ? "" : "Enter a title or an artist to search for.";
  }
  if (answers.length === 0 && sourcesVisited) {
    return "Search again to use the sources that are on now.";
  }
  const searching = answers.filter((one) => one.searching);
  const found = answers.some(({ results }) => results.length > 0);
  if (searching.length > 0) {
    const names = inWords(searching.map(({ name }) => name));
    return found
      ? `Pick the one that matches your picture. Still searching ${names}…`
      : `Searching ${names}…`;
  }
  if (found) {
    return "Pick the one that matches your picture.";
  }
  return answers.some(({ problem }) => !problem)
    ? NOTHING_FOUND
    : "";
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
  // A busy one says by itself how long to wait.
  return answer.busy ? (
    <p className="lookup-problem appears">{answer.problem}</p>
  ) : (
    <p className="lookup-problem appears">
      <b>{answer.name} could not be searched.</b> {answer.problem}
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
  const headingId = useId();
  const { answers, error, words, chosen } = lookup;
  const failed = answers?.filter(({ problem }) => problem !== null) ?? [];
  const results = answers?.flatMap((answer) => answer.results) ?? [];
  const status = statusOf(lookup);
  const searchable = words.trim() !== "";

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
        <h1 id={headingId}>Look it up</h1>
        <SourcesLink href={sourcesHref} onOpen={onOpenSources}>
          Sources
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
        <button type="submit" aria-label="Search" title="Search">
          <SearchIcon className="size-4.5" />
        </button>
        <input
          type="search"
          aria-label="Words to search for"
          enterKeyHint="search"
          autoComplete="off"
          maxLength={MAX_WORDS}
          value={words}
          onChange={(event) => lookup.setWords(event.target.value)}
        />
      </form>
      <div className="lookup-found">
        {/* Always there, so that a new text in it is announced. */}
        <p role="status" className="lookup-status">
          {status === NOTHING_FOUND ? (
            <span className="appears">{status}</span>
          ) : (
            status
          )}
        </p>
        {answers?.length === 0 && !lookup.sourcesVisited && (
          <p className="lookup-problem appears">
            No source is switched on. Turn one on under{" "}
            <SourcesLink href={sourcesHref} onOpen={onOpenSources}>
              Metadata sources
            </SourcesLink>
            .
          </p>
        )}
        <div role="alert">
          {error && <p className="lookup-problem appears">{error}</p>}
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
              Search again
            </button>
          )}
        {results.length > 0 && (
          <ul className="result-list" aria-label="Results">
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
