import { messages } from "@/features/adding/language/messages";
import { useMediaQuery } from "@/hooks/useMediaQuery";
import { useMessages } from "@/hooks/useMessages";
import type { PictureToAdd } from "@/features/adding/pictureToAdd";
import { percentOf } from "./progress";

/** How far the picture is while saving waits for it. It is there before it says
 * anything, so that a screen reader follows it. */
export default function SendingWords({
  picture,
  waits,
}: {
  picture: PictureToAdd;
  waits: boolean;
}) {
  const { arriving } = useMessages(messages);
  const isPhone = useMediaQuery("(width < 40rem)");
  let words = null;
  if (waits && picture.retrying) {
    words = isPhone ? arriving.tryingAgainShort : arriving.tryingAgain;
  } else if (waits) {
    words = arriving.sent(percentOf(picture.sent), (share) => (
      // It would be read out again for every percent.
      <span aria-hidden="true">{share}</span>
    ));
  }
  return (
    <p className="adding-not-added adding-progress" role="status">
      {words}
    </p>
  );
}
