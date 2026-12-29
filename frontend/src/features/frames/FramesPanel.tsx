import { useState } from "react";
import { StarIcon } from "@/components/icons";
import type { Frames } from "@/hooks/useFrames";
import { useMessages } from "@/hooks/useMessages";
import {
  keepWorks,
  makeFavorite,
  stopConnecting,
  type Frame,
} from "@/lib/framesApi";
import { frameProblem } from "@/lib/frameWords";
import { sharedMessages } from "@/lib/language/messages";
import { asError } from "@/lib/requestErrors";
import FrameRemoval from "./FrameRemoval";
import FrameSettings from "./FrameSettings";
import FrameStep from "./FrameStep";
import FrameTiles from "./FrameTiles";
import { messages } from "./messages";

const KEPT = [5, 10, 20, 50];

/** The Frames in Settings: all of them, and the settings of the chosen one. */
export default function FramesPanel({ frames }: { frames: Frames }) {
  const { tiles } = useMessages(messages);
  /** Undefined for the favorite, until another one is chosen. Null is a new one. */
  const [chosenId, setChosenId] = useState<string | null | undefined>(undefined);
  const [adding, setAdding] = useState(false);
  /** Where a TV asks the user now, for a new Frame. */
  const [askingAt, setAskingAt] = useState<string | null>(null);
  const [freshId, setFreshId] = useState<string | null>(null);
  const all = frames.frames;
  if (all.length === 0) {
    return <FrameStep frames={frames} onConnected={setFreshId} />;
  }

  const isNew = adding && chosenId === null;
  const frame = isNew
    ? null
    : (all.find(({ id }) => id === chosenId) ?? frames.favorite ?? all[0]);
  return (
    <>
      <FrameTiles
        frames={all}
        selectedId={frame?.id ?? null}
        onSelect={setChosenId}
        adding={adding}
        asking={askingAt !== null}
        onAdd={() => {
          setAdding(true);
          setChosenId(null);
        }}
      />
      <FrameSettings
        key={frame?.id ?? "new"}
        frame={frame}
        frames={frames}
        fresh={frame !== null && frame.id === freshId}
        onAsking={frame ? undefined : setAskingAt}
        onConnected={(id) => {
          setAdding(false);
          setChosenId(id);
          setFreshId(id);
        }}
      >
        {frame && all.length > 1 && <FavoriteRow frame={frame} frames={frames} />}
      </FrameSettings>
      {frame ? (
        <>
          <KeepRow key={`keep-${frame.id}`} frame={frame} frames={frames} />
          <FrameRemoval
            key={`remove-${frame.id}`}
            frame={frame}
            frames={frames}
            onRemoved={() => setChosenId(undefined)}
          />
        </>
      ) : (
        <button
          type="button"
          className="text-link frame-remove"
          onClick={() => {
            if (askingAt) {
              // Otherwise choosing Allow would still add it.
              stopConnecting(askingAt).then(frames.keep, () => undefined);
            }
            setAdding(false);
            setChosenId(undefined);
          }}
        >
          {tiles.doNotAdd}
        </button>
      )}
    </>
  );
}

interface RowProps {
  frame: Frame;
  frames: Frames;
}

/** Whether sending goes to this Frame, which only matters with several. */
function FavoriteRow({ frame, frames }: RowProps) {
  const shared = useMessages(sharedMessages);
  const words = useMessages(messages).favorite;
  const [problem, setProblem] = useState<Error | null>(null);
  const choose = () => {
    makeFavorite(frame.id).then(
      (told) => {
        setProblem(null);
        frames.keep(told);
      },
      (reason: unknown) => setProblem(asError(reason)),
    );
  };
  return (
    <div className={`switch-row ${frame.favorite ? "" : "frame-row"}`}>
      <span role="status">
        <span>{frame.favorite ? words.is : words.isNot}</span>
        <small>
          {problem
            ? frameProblem(problem, shared).advice
            : frame.favorite
              ? words.isNote
              : words.isNotNote(frames.favorite?.name ?? "")}
        </small>
      </span>
      {frame.favorite ? (
        <span className="frame-favorite">
          <StarIcon className="size-5" />
        </span>
      ) : (
        <button type="button" className="button" onClick={choose}>
          {words.choose}
        </button>
      )}
    </div>
  );
}

/** How many of the works that Artwall sent stay on the TV. */
function KeepRow({ frame, frames }: RowProps) {
  const shared = useMessages(sharedMessages);
  const words = useMessages(messages).keep;
  const [problem, setProblem] = useState<Error | null>(null);
  return (
    <div className="switch-row">
      <span>
        <span>{words.label}</span>
        <small>
          {problem ? frameProblem(problem, shared).advice : words.note}
        </small>
      </span>
      <select
        className="edit-input select-field frame-keep"
        aria-label={words.label}
        value={frame.keep ?? "all"}
        onChange={(event) => {
          const { value } = event.target;
          keepWorks(frame.id, value === "all" ? null : Number(value)).then(
            (told) => {
              setProblem(null);
              frames.keep(told);
            },
            (reason: unknown) => setProblem(asError(reason)),
          );
        }}
      >
        {KEPT.map((count) => (
          <option key={count} value={count}>
            {words.last(count)}
          </option>
        ))}
        <option value="all">{words.all}</option>
      </select>
    </div>
  );
}
