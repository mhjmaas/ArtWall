import { useState } from "react";
import { StarIcon } from "@/components/icons";
import type { Frames } from "@/hooks/useFrames";
import {
  frameProblem,
  keepWorks,
  makeFavorite,
  stopConnecting,
  type Frame,
} from "@/lib/framesApi";
import FrameRemoval from "./FrameRemoval";
import FrameSettings from "./FrameSettings";
import FrameStep from "./FrameStep";
import FrameTiles from "./FrameTiles";

const KEPT = [5, 10, 20, 50];

/** The Frames in Artwall setup: all of them, and the settings of the chosen one. */
export default function FramesPanel({ frames }: { frames: Frames }) {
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
          Do not add it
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
  const [problem, setProblem] = useState<string | null>(null);
  const choose = () => {
    makeFavorite(frame.id).then(
      (told) => {
        setProblem(null);
        frames.keep(told);
      },
      (reason: unknown) => setProblem(frameProblem(reason).advice),
    );
  };
  return (
    <div className={`switch-row ${frame.favorite ? "" : "frame-row"}`}>
      <span role="status">
        <span>{frame.favorite ? "This is your favorite" : "Send here first"}</span>
        <small>
          {problem ??
            (frame.favorite
              ? "Send goes here, until you choose another Frame."
              : `Send goes to the ${frames.favorite?.name} now.`)}
        </small>
      </span>
      {frame.favorite ? (
        <span className="frame-favorite">
          <StarIcon className="size-5" />
        </span>
      ) : (
        <button type="button" className="button" onClick={choose}>
          Make it the favorite
        </button>
      )}
    </div>
  );
}

/** How many of the works that Artwall sent stay on the TV. */
function KeepRow({ frame, frames }: RowProps) {
  const [problem, setProblem] = useState<string | null>(null);
  return (
    <div className="switch-row">
      <span>
        <span>Works that stay on the TV</span>
        <small>
          {problem ??
            "Artwall deletes the oldest ones it sent, and nothing else on the TV."}
        </small>
      </span>
      <select
        className="edit-input select-field frame-keep"
        aria-label="Works that stay on the TV"
        value={frame.keep ?? "all"}
        onChange={(event) => {
          const { value } = event.target;
          keepWorks(frame.id, value === "all" ? null : Number(value)).then(
            (told) => {
              setProblem(null);
              frames.keep(told);
            },
            (reason: unknown) => setProblem(frameProblem(reason).advice),
          );
        }}
      >
        {KEPT.map((count) => (
          <option key={count} value={count}>
            Last {count}
          </option>
        ))}
        <option value="all">All</option>
      </select>
    </div>
  );
}
