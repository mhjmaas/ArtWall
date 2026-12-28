import { useState } from "react";
import FrameScreen from "@/components/FrameScreen";
import type { Frames } from "@/hooks/useFrames";
import { useMessages } from "@/hooks/useMessages";
import type { Frame } from "@/lib/framesApi";
import { sharedMessages } from "@/lib/language/messages";
import { reasonOf } from "@/lib/requestErrors";
import FrameSettings from "./FrameSettings";
import { messages } from "./messages";
import type { LinkStep } from "./useFrameLink";

/** The TV as it is at this step: dark, with its question, or with a work on it. */
function OneScreen({ frame, step }: { frame: Frame | null; step: LinkStep }) {
  const { screen } = useMessages(messages);
  const asking = step.at === "asking";
  const shows = asking ? null : (frame?.shows ?? null);
  const label = asking
    ? screen.asks
    : shows
      ? screen.shows(shows.title)
      : screen.dark;
  return (
    <FrameScreen
      artwork={shows}
      size="large"
      dot
      label={label}
      // On a phone it only takes room while it has something to show.
      className={asking || shows ? "" : "max-sm:hidden"}
    >
      {asking ? (
        <span className="frame-asks">
          {screen.question}
          <span>
            <span>{screen.allow}</span>
            <span>{screen.deny}</span>
          </span>
        </span>
      ) : (
        frame?.state === "connected" && screen.ready
      )}
    </FrameScreen>
  );
}

/** Connects one Frame, with a picture of what the TV does: the first one in Artwall
 * setup, and the one of the first-time setup. */
export default function FrameStep({
  frames,
  onConnected,
}: {
  frames: Frames;
  onConnected?: (id: string) => void;
}) {
  const shared = useMessages(sharedMessages);
  const words = useMessages(messages);
  const [connectedId, setConnectedId] = useState<string | null>(null);
  const { household, favorite, problem } = frames;
  if (!household) {
    return (
      problem && <p role="alert">{words.notLoaded(reasonOf(problem, shared))}</p>
    );
  }
  return (
    <>
      <FrameSettings
        key={favorite?.id ?? "new"}
        frame={favorite}
        frames={frames}
        fresh={favorite?.id === connectedId}
        onConnected={(id) => {
          setConnectedId(id);
          onConnected?.(id);
        }}
        picture={(step) => <OneScreen frame={favorite} step={step} />}
      />
      <p className="frame-private">{words.private}</p>
    </>
  );
}
