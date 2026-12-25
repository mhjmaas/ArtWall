import { useEffect, useRef } from "react";
import CardFoot from "@/components/CardFoot";
import FramedPicture, {
  BARE_SCREEN,
  type ScreenView,
} from "@/components/FramedPicture";
import { ChevronIcon } from "@/components/icons";
import { useMediaQuery } from "@/hooks/useMediaQuery";
import { fitsFrame } from "@/lib/artworkShape";
import { usePageKeys } from "@/lib/keyboard";
import { followInPage } from "@/lib/navigation/routing";
import PictureLabel from "./PictureLabel";
import type { PictureToAdd } from "./pictureToAdd";
import { useFilePicker } from "./useFilePicker";

/** A Frame is black, whatever hangs in it. The finish follows a hash. */
const BLACK_FINISH = "00000000";

interface AddingPageProps {
  picture: PictureToAdd;
  /** How the favorite Frame shows a work that does not fit it. */
  screen: ScreenView;
  wallHref: string;
  onChoose: (file: File) => void;
  onTryAgain: () => void;
  onClose: () => void;
}

/** The first step of adding a picture: how it looks on the Frame. */
export default function AddingPage({
  picture,
  screen,
  wallHref,
  onChoose,
  onTryAgain,
  onClose,
}: AddingPageProps) {
  const mainRef = useRef<HTMLElement>(null);
  // As in adding.css. The label hangs beside the Frame then.
  const beside = useMediaQuery("(width >= 75rem) and (height >= 40rem)");
  const picker = useFilePicker(onChoose);
  const { file, shown, problem } = picture;
  usePageKeys({ Escape: onClose });
  useEffect(() => {
    // What chose the file is gone, or about to go.
    mainRef.current?.focus({ preventScroll: true });
  }, [file]);

  const cancel = (
    <button type="button" className="button" onClick={onClose}>
      Cancel
    </button>
  );
  const wayOn = problem && (
    <button
      type="button"
      className="button button-filled"
      onClick={() => {
        if (problem.aboutFile) {
          picker.open();
        } else {
          // This button goes away, so the focus moves to what it is about.
          mainRef.current?.focus({ preventScroll: true });
          onTryAgain();
        }
      }}
    >
      {problem.aboutFile ? "Choose another" : "Try again"}
    </button>
  );

  // As on the wall, the ledge comes first in the page and only looks last.
  return (
    <div className="wall-surface adding-page">
      <header className="adding-header">
        <div className="wall-ledge adding-ledge ledge">
          {beside ? (
            <a
              href={wallHref}
              className="button"
              aria-label="Back to wall"
              onClick={followInPage(onClose)}
            >
              <ChevronIcon back />
              Wall
            </a>
          ) : (
            cancel
          )}
          <p className="adding-step">Step 1 of 2</p>
          {!beside && wayOn}
        </div>
      </header>
      <main ref={mainRef} className="adding-main outline-none" tabIndex={-1}>
        <div
          className="adding-frame"
          data-refused={problem?.aboutFile || undefined}
        >
          <FramedPicture
            // Another picture does not glide out of the mat of the last one.
            key={shown ? "shown" : "empty"}
            className="adding-picture"
            artwork={{
              sha256: BLACK_FINISH,
              width: shown?.width ?? null,
              height: shown?.height ?? null,
              orientation: null,
            }}
            state={shown ? "loaded" : "loading"}
            image={
              shown
                ? { src: shown.src, alt: "Your picture", draggable: false }
                : { alt: "" }
            }
            screen={shown ? (fitsFrame(shown) ? BARE_SCREEN : screen) : undefined}
          />
        </div>
        <PictureLabel
          picture={picture}
          offersMats={screen.color !== null}
          foot={
            beside && (
              <CardFoot>
                {cancel}
                {wayOn}
              </CardFoot>
            )
          }
        />
        {picker.input}
      </main>
    </div>
  );
}
