import { useState } from "react";
import FrameScreen from "@/components/FrameScreen";
import type { Frames } from "@/hooks/useFrames";
import type { Frame } from "@/lib/framesApi";
import FrameSettings from "./FrameSettings";
import type { LinkStep } from "./useFrameLink";

/** The TV as it is at this step: dark, with its question, or with a work on it. */
function OneScreen({ frame, step }: { frame: Frame | null; step: LinkStep }) {
  const asking = step.at === "asking";
  const shows = asking ? null : (frame?.shows ?? null);
  const label = asking
    ? "Your TV asks whether Artwall may connect. Allow is chosen."
    : shows
      ? `Now on your Frame: ${shows.title}`
      : "Your Frame, still dark";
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
          Allow Artwall to connect?
          <span>
            <span>Allow</span>
            <span>Deny</span>
          </span>
        </span>
      ) : (
        frame?.state === "connected" && "Ready for your art"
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
  const [connectedId, setConnectedId] = useState<string | null>(null);
  const { household, favorite, problem } = frames;
  if (!household) {
    return problem && <p role="alert">{problem}</p>;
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
      <p className="frame-private">
        Your art goes to this TV only, over your own network.
      </p>
    </>
  );
}
