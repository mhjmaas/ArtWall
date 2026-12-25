import { useEffect, useRef } from "react";
import CardFoot from "@/components/CardFoot";
import FramedPicture, {
  BARE_SCREEN,
  type ScreenView,
} from "@/components/FramedPicture";
import { useMediaQuery } from "@/hooks/useMediaQuery";
import { fitsFrame } from "@/lib/artworkShape";
import { usePageKeys } from "@/lib/keyboard";
import AddingLedge from "./AddingLedge";
import PictureLabel from "./PictureLabel";
import type { PictureToAdd } from "./pictureToAdd";
import { BESIDE, BLACK_FINISH } from "./steps";
import { useFilePicker } from "./useFilePicker";

interface AddingPageProps {
  picture: PictureToAdd;
  /** How the favorite Frame shows a work that does not fit it. */
  screen: ScreenView;
  /** Settings is open over the page, which waits as it is. */
  covered: boolean;
  wallHref: string;
  onChoose: (file: File) => void;
  onTryAgain: () => void;
  /** On to the folder and the rest. */
  onNext: () => void;
  onClose: () => void;
}

/** The first step of adding a picture: how it looks on the Frame. */
export default function AddingPage({
  picture,
  screen,
  covered,
  wallHref,
  onChoose,
  onTryAgain,
  onNext,
  onClose,
}: AddingPageProps) {
  const mainRef = useRef<HTMLElement>(null);
  const beside = useMediaQuery(BESIDE);
  const picker = useFilePicker(onChoose);
  const { file, shown, problem } = picture;
  usePageKeys(covered ? {} : { Escape: onClose });
  useEffect(() => {
    // What chose the file is gone, or about to go.
    mainRef.current?.focus({ preventScroll: true });
  }, [file]);

  const cancel = (
    <button type="button" className="button" onClick={onClose}>
      Cancel
    </button>
  );
  const again = problem && (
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
  const wayOn = again ?? (
    <button
      type="button"
      className="button button-filled"
      aria-disabled={!shown}
      onClick={() => {
        if (shown) {
          onNext();
        }
      }}
    >
      Next
    </button>
  );

  return (
    <div className="wall-surface adding-page">
      <AddingLedge
        wall={beside ? { href: wallHref, onOpen: onClose } : null}
        back={cancel}
        wayOn={wayOn}
      >
        <p className="adding-step">Step 1 of 2</p>
      </AddingLedge>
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
