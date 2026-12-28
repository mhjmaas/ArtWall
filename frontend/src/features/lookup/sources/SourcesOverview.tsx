import type { ReactNode } from "react";
import { PlusIcon } from "@/components/icons";
import { useMessages } from "@/hooks/useMessages";
import { isConnected } from "@/features/lookup/web/api";
import { messages as webMessages } from "@/features/lookup/web/messages";
import { engineInUse } from "@/features/lookup/web/words";
import { sharedMessages } from "@/lib/language/messages";
import { reasonOf } from "@/lib/requestErrors";
import { WIKIPEDIA_ID, type Source } from "./api";
import { CONTACT_LEVEL, NEW_LEVEL, WEB_LEVEL } from "./levels";
import { messages } from "./messages";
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
  const words = useMessages(messages);
  const webWords = useMessages(webMessages);
  const shared = useMessages(sharedMessages);
  const { list, loadError, notSwitched, contact } = state;
  const { web, loadError: webLoadError, error: webError } = state.web;
  if (loadError) {
    return <SourcesProblem error={loadError} onRetry={state.reload} />;
  }
  if (!list) {
    return <p role="status">{words.loading}</p>;
  }

  const entry = (source: Source) => (
    <SourceEntry
      key={source.id}
      level={source.id}
      name={source.name}
      line={words.goodFor[source.id] ?? words.addedByYou}
      toSetUp={source.id === WIKIART_ID && !source.has_key}
      onOpen={onOpen}
    >
      <Switch
        label={words.use(source.name)}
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
    notSwitched && sources.some(({ id }) => id === notSwitched.source.id)
      ? words.notSwitched(
          notSwitched.source.name,
          reasonOf(notSwitched.reason, shared),
        )
      : null;

  return (
    <>
      <Group
        {...words.groups.museums}
        problems={[failed(others)]}
      >
        {others.map(entry)}
        <SourceEntry
          level={NEW_LEVEL}
          name={words.own.add}
          line={words.own.addLine}
          icon={<PlusIcon />}
          onOpen={onOpen}
        />
      </Group>
      <Group
        {...words.groups.last}
        problems={[
          failed(wikiArt),
          webError,
          webLoadError && webWords.notLoaded(reasonOf(webLoadError, shared)),
        ]}
      >
        {wikiArt.map(entry)}
        {web && (
          <SourceEntry
            level={WEB_LEVEL}
            name={webWords.title}
            line={webWords.note(engineInUse(web))}
            toSetUp={!isConnected(web)}
            onOpen={onOpen}
          >
            <Switch
              label={webWords.use}
              on={web.enabled}
              onChange={state.web.setEnabled}
            />
          </SourceEntry>
        )}
      </Group>
      <div className="source-groups">
        <Group
          {...words.groups.descriptions}
          problems={[failed(wikipedia)]}
        >
          {wikipedia.map(entry)}
        </Group>
        <Group {...words.groups.asking}>
          <SourceEntry
            level={CONTACT_LEVEL}
            name={words.contact.title}
            line={
              contact.loadError
                ? words.contact.notLoadedShort
                : contact.address === null
                  ? words.contact.loading
                  : contact.address || words.contact.notGiven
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
  error: Error;
  onRetry: () => void;
}) {
  const words = useMessages(messages);
  const shared = useMessages(sharedMessages);
  return (
    <>
      <p role="alert" className="edit-problem">
        {words.notLoaded(reasonOf(error, shared))}
      </p>
      <button type="button" className="text-link" onClick={onRetry}>
        {shared.tryAgain}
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
