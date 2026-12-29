import { messages } from "@/features/adding/language/messages";
import { useMessages } from "@/hooks/useMessages";
import type { WayOut } from "@/features/adding/AddingLedge";
import StepWithoutPicture from "@/features/adding/StepWithoutPicture";
import type { Search } from "@/features/adding/usePictureToAdd";

interface ChoosePageProps {
  search: Search;
  wayOut: WayOut;
  /** Open the choice of a file. */
  onChoose: () => void;
  /** Take a file that was dropped instead. */
  onDrop: (file: File) => void;
  onClose: () => void;
}

/** The first step without a picture: while the server is asked for the one from before,
 * and when that is gone, because the choice of a file only opens after a press. */
export default function ChoosePage({
  search,
  wayOut,
  onChoose,
  onDrop,
  onClose,
}: ChoosePageProps) {
  const words = useMessages(messages);
  const canChoose = search !== "asking";
  return (
    <StepWithoutPicture
      wayOut={wayOut}
      onDrop={onDrop}
      onClose={onClose}
      wayOn={
        canChoose && (
          <button
            type="button"
            className="button button-filled"
            onClick={onChoose}
          >
            {words.choosing.action}
          </button>
        )
      }
    >
      <h1>{words.picture}</h1>
      <p role="status">
        {search === "trying"
          ? words.arriving.tryingAgain
          : canChoose && words.choosing.text}
      </p>
    </StepWithoutPicture>
  );
}
