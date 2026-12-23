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
  onWall: () => void;
  /** Starting is on its way. */
  busy: boolean;
  onStart: () => void;
  onTry: () => void;
}

/** How many works it tries at most, as the server does. */
const TRIED = 12;

const count = (number: number, one: string, many: string) =>
  `${number.toLocaleString("en")} ${number === 1 ? one : many}`;

/** The last step of the first-time setup, with what the other steps set up. */
export default function FirstSetupReady({
  frame,
  model,
  onChange,
  onWall,
  busy,
  onStart,
  onTry,
}: FirstSetupReadyProps) {
  const { folders } = useFolders();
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
          value: folders && count(folders.summary.art, "work", "works"),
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
      text={
        model
          ? "It works in the background, and you can pause it. What you fill in yourself never changes."
          : "Without a model, you can edit and look up details yourself."
      }
    >
      {model ? (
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
