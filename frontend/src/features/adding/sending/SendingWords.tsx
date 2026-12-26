import { useMediaQuery } from "@/hooks/useMediaQuery";
import type { PictureToAdd } from "@/features/adding/pictureToAdd";
import { TRYING_AGAIN } from "@/features/adding/problems";
import { percentOf } from "./SendingBar";

/** How far the picture is while saving waits for it. It is there before it says
 * anything, so that a screen reader follows it. */
export default function SendingWords({
  picture,
  waits,
}: {
  picture: PictureToAdd;
  waits: boolean;
}) {
  const isPhone = useMediaQuery("(width < 40rem)");
  let words = null;
  if (waits && picture.retrying) {
    words = isPhone ? "No answer. Trying again…" : TRYING_AGAIN;
  } else if (waits) {
    words = (
      <>
        Sending your picture
        {/* It would be read out again for every percent. */}
        <span aria-hidden="true">, {percentOf(picture.sent)}%</span>
      </>
    );
  }
  return (
    <p className="adding-not-added adding-progress" role="status">
      {words}
    </p>
  );
}
