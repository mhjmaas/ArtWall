import { useState } from "react";
import { messages } from "@/features/adding/language/messages";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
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
  const { tryAgain: tryAgainWords } = useMessages(sharedMessages);
  const { noAnswer, readOnly } = useMessages(messages);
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
          {tryAgainWords}
        </button>
      }
    >
      <h1>{readOnly.title}</h1>
      {/* Anew after each try, so that it shows and is heard that nothing changed. */}
      <div key={tries} role="alert" className="adding-words appears">
        <p>{answered ? readOnly.text : noAnswer}</p>
        <p className="adding-soft">
          {readOnly.allow}{" "}
          {isHomeAssistantApp
            ? readOnly.inHomeAssistant((words) => <strong>{words}</strong>)
            : readOnly.inDocker}
        </p>
      </div>
    </StepWithoutPicture>
  );
}
