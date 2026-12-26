import { useQueue } from "@/features/curator/useQueue";
import { useFolders } from "@/features/folders/useFolders";
import ReadyStep from "@/features/first-setup/ReadyStep";
import type { Step } from "@/features/first-setup/api";
import { useLists } from "@/features/lists/useLists";
import { useSourcesInUse } from "@/features/lookup/sources/hooks/useSourcesInUse";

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

const count = (number: number, one: string, many: string) =>
  `${number.toLocaleString("en-GB")} ${number === 1 ? one : many}`;

/** What happens next. */
function textOf(hasModel: boolean, hasArt: boolean): string {
  if (!hasArt) {
    return hasModel
      ? "The Curator starts with the first work of art that you add."
      : "Add your first picture now, or do it later from the wall.";
  }
  return hasModel
    ? "It works in the background, and you can pause it. What you fill in yourself never changes."
    : "Without a model, you can edit and look up details yourself.";
}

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
          name: "Art",
          value: onAdd
            ? "No pictures yet"
            : folders && count(folders.summary.art, "work", "works"),
          onChange: () => onChange("folders"),
        },
        {
          name: "Frame",
          value: frame ?? "Not connected",
          onChange: () => onChange("frame"),
        },
        {
          name: "Model",
          value: model ?? "Not connected",
          onChange: () => onChange("model"),
        },
        {
          name: "Lists",
          value:
            lists &&
            [
              count(lists.styles.length, "style", "styles"),
              count(lists.tags.length, "tag", "tags"),
              count(lists.collections.length, "collection", "collections"),
            ].join(", "),
          onChange: () => onChange("lists"),
        },
        {
          name: "Sources",
          value:
            sources &&
            ([...sources.names, ...(sources.web ? ["web search"] : [])].join(
              ", ",
            ) ||
              "None"),
          onChange: () => onChange("sources"),
        },
      ]}
      text={textOf(model !== null, onAdd === null)}
    >
      {onAdd ? (
        <>
          <button
            type="button"
            className="button button-filled"
            disabled={busy}
            onClick={onAdd}
          >
            Add a picture
          </button>
          <button
            type="button"
            className="button"
            disabled={busy}
            onClick={onWall}
          >
            Go to the wall
          </button>
        </>
      ) : model ? (
        <>
          <button
            type="button"
            className="button button-filled"
            disabled={busy}
            onClick={onStart}
          >
            Start curating
          </button>
          {few ? (
            <button
              type="button"
              className="button"
              disabled={busy}
              onClick={onTry}
            >
              Try {count(few, "work", "works")} first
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
          Go to the wall
        </button>
      )}
    </ReadyStep>
  );
}
