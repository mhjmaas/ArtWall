import { useEffect, useRef, type ReactNode } from "react";
import CardFoot from "@/components/CardFoot";
import { BARE_SCREEN, type ScreenView } from "@/components/FramedPicture";
import { useMediaQuery } from "@/hooks/useMediaQuery";
import { fitsFrame } from "@/lib/artworkShape";
import { usePageKeys } from "@/lib/keyboard";
import { followInPage } from "@/lib/navigation/routing";
import AddingLedge from "./AddingLedge";
import CropFrame from "@/features/adding/crop/CropFrame";
import DropOnStep from "@/features/adding/dropping/DropOnStep";
import type { OpenWork } from "@/features/adding/known/KnownNote";
import type { Cropping } from "@/features/adding/crop/useCrop";
import PictureLabel from "./PictureLabel";
import type { PictureToAdd } from "./pictureToAdd";
import { BESIDE } from "./steps";
import { useFilePicker } from "./useFilePicker";

interface AddingPageProps {
  picture: PictureToAdd;
  cropping: Cropping;
  /** How the favorite Frame shows a work that does not fit it. */
  screen: ScreenView;
  /** Settings is open over the page, which waits as it is. */
  covered: boolean;
  wallHref: string;
  onChoose: (file: File) => void;
  /** Take a file that was dropped in its place. Null while the step cannot. */
  onDrop: ((file: File) => void) | null;
  onTryAgain: () => void;
  /** The way to the work that is the very same file, if it hangs. */
  way: OpenWork | null;
  /** On to the folder and the rest. */
  onNext: () => void;
  /** Leave, or ask first. */
  onClose: () => void;
  /** What the page asks, if anything. */
  question: ReactNode;
}

/** The first step of adding a picture: how it looks on the Frame,
 * whole or cropped. */
export default function AddingPage({
  picture,
  cropping,
  screen,
  covered,
  wallHref,
  onChoose,
  onDrop,
  onTryAgain,
  way,
  onNext,
  onClose,
  question,
}: AddingPageProps) {
  const mainRef = useRef<HTMLElement>(null);
  const beside = useMediaQuery(BESIDE);
  const picker = useFilePicker({ choose: onChoose });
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
        if (problem.about === "file") {
          picker.open();
        } else {
          // This button goes away, so the focus moves to what it is about.
          mainRef.current?.focus({ preventScroll: true });
          onTryAgain();
        }
      }}
    >
      {problem.about === "file" ? "Choose another" : "Try again"}
    </button>
  );
  const toWork = way && !cropping.isOn && (
    <a
      className="button button-filled"
      href={way.href}
      onClick={followInPage(way.open)}
    >
      Open the work
    </a>
  );
  const wayOn = again || toWork || (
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
        {!beside && question}
      </AddingLedge>
      <main ref={mainRef} className="adding-main outline-none" tabIndex={-1}>
        <CropFrame
          shown={shown}
          refused={problem?.about === "file"}
          screen={shown && fitsFrame(shown) ? BARE_SCREEN : screen}
          cropping={cropping}
        />
        <PictureLabel
          picture={picture}
          cropping={cropping}
          offersMats={screen.color !== null}
          way={way}
          foot={
            beside && (
              <CardFoot>
                {cancel}
                {wayOn}
                {question}
              </CardFoot>
            )
          }
        />
        {picker.input}
      </main>
      <DropOnStep take={onDrop} />
    </div>
  );
}
