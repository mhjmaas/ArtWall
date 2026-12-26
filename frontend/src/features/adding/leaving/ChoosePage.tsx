import { TRYING_AGAIN } from "@/features/adding/problems";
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
            Choose a picture
          </button>
        )
      }
    >
      <h1>Your picture</h1>
      <p role="status">
        {search === "trying"
          ? TRYING_AGAIN
          : canChoose && "Choose the picture that you want to add."}
      </p>
    </StepWithoutPicture>
  );
}
