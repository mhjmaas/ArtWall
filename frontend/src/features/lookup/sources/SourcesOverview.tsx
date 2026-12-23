import type { ReactNode } from "react";
import { PlusIcon } from "@/components/icons";
import { isConnected } from "@/features/lookup/web/api";
import { webSearchNote } from "@/features/lookup/web/words";
import { lineAbout } from "./AboutSource";
import { WIKIPEDIA_ID, type Source } from "./api";
import { CONTACT_LEVEL, NEW_LEVEL, WEB_LEVEL } from "./levels";
import SourceEntry from "./SourceEntry";
import Switch from "./Switch";
import type { SourcesState } from "@/features/lookup/sources/hooks/useSources";
import { WIKIART_ID } from "./wikiArtApi";

interface SourcesOverviewProps {
  state: SourcesState;
  onOpen: (level: string) => void;
}

/** Everything that Artwall can look details up in, by when it asks that. */
export default function SourcesOverview({
  state,
  onOpen,
}: SourcesOverviewProps) {
  const { list, loadError, contact } = state;
  const { web, loadError: webLoadError, error: webError } = state.web;
  if (loadError) {
    return <SourcesProblem error={loadError} onRetry={state.reload} />;
  }
  if (!list) {
    return <p role="status">Loading sources…</p>;
  }

  const entry = (source: Source) => (
    <SourceEntry
      key={source.id}
      level={source.id}
      name={source.name}
      line={lineAbout(source)}
      toSetUp={source.id === WIKIART_ID && !source.has_key}
      onOpen={onOpen}
    >
      <Switch
        name={source.name}
        on={source.enabled}
        onChange={(on) => state.setEnabled(source, on)}
      />
    </SourceEntry>
  );
  const wikiArt = list.filter(({ id }) => id === WIKIART_ID);
  const wikipedia = list.filter(({ id }) => id === WIKIPEDIA_ID);
  const others = list.filter(
    (source) => !wikiArt.includes(source) && !wikipedia.includes(source),
  );
  /** What went wrong with a switch, near where it is. */
  const failed = (sources: Source[]) =>
    sources.some(({ id }) => id === state.errorId) ? state.error : null;

  return (
    <>
      <Group
        title="Museums and open collections"
        line="Every lookup asks these."
        problems={[failed(others)]}
      >
        {others.map(entry)}
        <SourceEntry
          level={NEW_LEVEL}
          name="Add a source"
          line="Any public API, without code"
          icon={<PlusIcon />}
          onOpen={onOpen}
        />
      </Group>
      <Group
        title="When those have no match"
        line="The Curator asks these last."
        problems={[
          failed(wikiArt),
          webError,
          webLoadError && `Web search could not be loaded. ${webLoadError}`,
        ]}
      >
        {wikiArt.map(entry)}
        {web && (
          <SourceEntry
            level={WEB_LEVEL}
            name="Web search"
            line={webSearchNote(web)}
            toSetUp={!isConnected(web)}
            onOpen={onOpen}
          >
            <Switch
              name="web search"
              on={web.enabled}
              onChange={state.web.setEnabled}
            />
          </SourceEntry>
        )}
      </Group>
      <div className="source-groups">
        <Group
          title="For descriptions"
          line="Once a work is found."
          problems={[failed(wikipedia)]}
        >
          {wikipedia.map(entry)}
        </Group>
        <Group title="Who is asking" line="Some sources want to know.">
          <SourceEntry
            level={CONTACT_LEVEL}
            name="Your contact address"
            line={
              contact.loadError
                ? "Could not be loaded"
                : contact.address === null
                  ? "Loading…"
                  : contact.address || "Not given"
            }
            onOpen={onOpen}
          />
        </Group>
      </div>
    </>
  );
}

/** Why there are no sources to show, and a way to try again. */
export function SourcesProblem({
  error,
  onRetry,
}: {
  error: string;
  onRetry: () => void;
}) {
  return (
    <>
      <p role="alert" className="edit-problem">
        The sources could not be loaded. {error}
      </p>
      <button type="button" className="text-link" onClick={onRetry}>
        Try again
      </button>
    </>
  );
}

interface GroupProps {
  title: string;
  line: string;
  /** What went wrong with one of its entries, where something did. */
  problems?: (string | null)[];
  children: ReactNode;
}

function Group({ title, line, problems = [], children }: GroupProps) {
  return (
    <div className="source-group">
      <h3 className="source-heading">{title}</h3>
      <p>{line}</p>
      <ul className="source-entries" aria-label={title}>
        {children}
      </ul>
      {problems.map(
        (problem) =>
          problem && (
            <p key={problem} role="alert" className="edit-problem">
              {problem}
            </p>
          ),
      )}
    </div>
  );
}
