import { useQueue } from "@/features/curator/useQueue";
import { useFolders } from "@/features/folders/useFolders";
import ReadyStep from "@/features/first-setup/ReadyStep";
import type { Step } from "@/features/first-setup/api";
import { messages } from "@/features/first-setup/messages";
import { useLists } from "@/features/lists/useLists";
import { useSourcesInUse } from "@/features/lookup/sources/hooks/useSourcesInUse";
import { useLanguage } from "@/hooks/useLanguage";
import { useMessages } from "@/hooks/useMessages";
import { LANGUAGE_NAMES } from "@/lib/language/language";
import { sharedMessages } from "@/lib/language/messages";

interface FirstSetupReadyProps {
  /** What the user calls the Frame, or null without one. */
  frame: string | null;
  /** The name of the Curator's model, or null without one. */
  model: string | null;
  onChange: (step: Step) => void;
  /** The catalog's snapshot, which changes while art is copied. */
  snapshot: number | null;
  /** Finish, and add the first picture. Null when there are pictures. */
  onAdd: (() => void) | null;
  onWall: () => void;
  /** Starting is on its way. */
  busy: boolean;
  onStart: () => void;
  onTry: () => void;
}

/** How many works it tries at most, as the server does. */
const TRIED = 12;

/** The last step of the first-time setup, with what the other steps set up. */
export default function FirstSetupReady({
  frame,
  model,
  onChange,
  snapshot,
  onAdd,
  onWall,
  busy,
  onStart,
  onTry,
}: FirstSetupReadyProps) {
  const { addPicture } = useMessages(sharedMessages).wall;
  const { language } = useLanguage();
  const { noPictures, ready } = useMessages(messages);
  const { parts, next } = ready;
  const hasModel = model !== null;
  const { folders } = useFolders(snapshot);
  const { lists } = useLists();
  const sources = useSourcesInUse();
  // The art that it can try, which leaves out what it curated already.
  const { status } = useQueue();
  const few = status && Math.min(TRIED, status.more);
  return (
    <ReadyStep
      rows={[
        {
          name: parts.language,
          value: LANGUAGE_NAMES[language],
          onChange: () => onChange("language"),
        },
        {
          name: parts.art,
          value: onAdd
            ? noPictures
            : folders && ready.works(folders.summary.art),
          onChange: () => onChange("folders"),
        },
        {
          name: parts.frame,
          value: frame ?? ready.notConnected,
          onChange: () => onChange("frame"),
        },
        {
          name: parts.model,
          value: model ?? ready.notConnected,
          onChange: () => onChange("model"),
        },
        {
          name: parts.lists,
          value:
            lists &&
            ready.lists(
              lists.styles.length,
              lists.tags.length,
              lists.collections.length,
            ),
          onChange: () => onChange("lists"),
        },
        {
          name: parts.sources,
          value:
            sources && ready.sources(sources.names, sources.web),
          onChange: () => onChange("sources"),
        },
      ]}
      text={
        onAdd
          ? hasModel
            ? next.curatorWaits
            : next.addPicture
          : hasModel
            ? next.curates
            : next.byHand
      }
    >
      {onAdd ? (
        <>
          <button
            type="button"
            className="button button-filled"
            disabled={busy}
            onClick={onAdd}
          >
            {addPicture}
          </button>
          <button
            type="button"
            className="button"
            disabled={busy}
            onClick={onWall}
          >
            {ready.toWall}
          </button>
        </>
      ) : hasModel ? (
        <>
          <button
            type="button"
            className="button button-filled"
            disabled={busy}
            onClick={onStart}
          >
            {ready.start}
          </button>
          {few ? (
            <button
              type="button"
              className="button"
              disabled={busy}
              onClick={onTry}
            >
              {ready.tryFirst(few)}
            </button>
          ) : null}
        </>
      ) : (
        <button
          type="button"
          className="button button-filled"
          disabled={busy}
          onClick={onWall}
        >
          {ready.toWall}
        </button>
      )}
    </ReadyStep>
  );
}
