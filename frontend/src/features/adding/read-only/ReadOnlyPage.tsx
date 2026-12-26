import { useState } from "react";
import { NO_ANSWER } from "@/features/adding/problems";
import type { WayOut } from "@/features/adding/AddingLedge";
import StepWithoutPicture from "@/features/adding/StepWithoutPicture";
import { isHomeAssistantApp } from "@/lib/navigation/prefix";

interface ReadOnlyPageProps {
  wayOut: WayOut;
  /** Look again, and go on when Artwall can write now. Fails without an answer. */
  onTryAgain: () => Promise<void>;
  /** Take a file that was dropped, for when it can go on. */
  onDrop: (file: File) => void;
  onClose: () => void;
}

/** Tells that nothing can be added, and what to allow, in the place of the first step. */
export default function ReadOnlyPage({
  wayOut,
  onTryAgain,
  onDrop,
  onClose,
}: ReadOnlyPageProps) {
  const [tries, setTries] = useState(0);
  const [looking, setLooking] = useState(false);
  const [answered, setAnswered] = useState(true);

  const tryAgain = async () => {
    if (looking) {
      return;
    }
    setLooking(true);
    try {
      await onTryAgain();
      setAnswered(true);
    } catch {
      setAnswered(false);
    }
    setTries((before) => before + 1);
    setLooking(false);
  };

  return (
    <StepWithoutPicture
      wayOut={wayOut}
      onDrop={onDrop}
      onClose={onClose}
      wayOn={
        <button
          type="button"
          className="button button-filled"
          aria-disabled={looking}
          onClick={() => void tryAgain()}
        >
          Try again
        </button>
      }
    >
      <h1>Artwall can only read your art folder</h1>
      {/* Anew after each try, so that it shows and is heard that nothing changed. */}
      <div key={tries} role="alert" className="adding-words appears">
        {answered ? (
          <p>It cannot add pictures until it may write there as well.</p>
        ) : (
          <p>{NO_ANSWER}</p>
        )}
        <p className="adding-soft">
          Give the user that runs Artwall permission to write in the folder.{" "}
          {isHomeAssistantApp ? (
            <>
              In Home Assistant, switch <strong>Read-only</strong> off for the
              storage with your art, and start Artwall again.
            </>
          ) : (
            "In Docker, also take “read_only” or “readonly” away from the art folder, and start Artwall again."
          )}
        </p>
      </div>
    </StepWithoutPicture>
  );
}
