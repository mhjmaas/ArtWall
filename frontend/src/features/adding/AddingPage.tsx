import { useEffect, useRef, type ReactNode } from "react";
import CardFoot from "@/components/CardFoot";
import { BARE_SCREEN, type ScreenView } from "@/components/FramedPicture";
import { useMediaQuery } from "@/hooks/useMediaQuery";
import { useMessages } from "@/hooks/useMessages";
import { usePageKeys } from "@/lib/keyboard";
import { sharedMessages } from "@/lib/language/messages";
import { followInPage } from "@/lib/navigation/routing";
import AddingLedge, { type WayOut } from "./AddingLedge";
import CropFrame from "@/features/adding/crop/CropFrame";
import DropOnStep from "@/features/adding/dropping/DropOnStep";
import type { WorksAlike } from "@/features/adding/known/AlikeNote";
import { hangs } from "@/features/adding/known/known";
import type { Cropping } from "@/features/adding/crop/useCrop";
import { messages } from "./language/messages";
import PictureLabel from "./PictureLabel";
import type { PictureToAdd } from "./pictureToAdd";
import { BESIDE, wholeScreen } from "./steps";
import { useFilePicker } from "./useFilePicker";

interface AddingPageProps {
  picture: PictureToAdd;
  cropping: Cropping;
  /** How the favorite Frame shows a work that does not fit it. */
  screen: ScreenView;
  /** Settings is open over the page, which waits as it is. */
  covered: boolean;
  wayOut: WayOut;
  onChoose: (file: File) => void;
  /** Take a file that was dropped in its place. Null while the step cannot. */
  onDrop: ((file: File) => void) | null;
  onTryAgain: () => void;
  /** The works that the picture shows too. */
  alike: WorksAlike;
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
  wayOut,
  onChoose,
  onDrop,
  onTryAgain,
  alike,
  onNext,
  onClose,
  question,
}: AddingPageProps) {
  const { forms, tryAgain } = useMessages(sharedMessages);
  const words = useMessages(messages);
  const mainRef = useRef<HTMLElement>(null);
  const beside = useMediaQuery(BESIDE);
  const picker = useFilePicker({ choose: onChoose });
  const { file, shown, problem, known } = picture;
  // A crop that is kept from before needs no mat.
  const board = cropping.toKeep.isOn ? BARE_SCREEN : screen;
  usePageKeys(covered ? {} : { Escape: onClose });
  useEffect(() => {
    // What chose the file is gone, or about to go.
    mainRef.current?.focus({ preventScroll: true });
  }, [file]);

  const cancel = (
    <button type="button" className="button" onClick={onClose}>
      {forms.cancel}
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
      {problem.about === "file" ? words.chooseAnother : tryAgain}
    </button>
  );
  const way =
    hangs(known) && !cropping.isOn ? alike.wayTo(known.artwork) : null;
  const toWork = way && (
    <a
      className="button button-filled"
      href={way.href}
      onClick={followInPage(way.open)}
    >
      {words.openWork}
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
      {words.next}
    </button>
  );

  return (
    <div className="wall-surface adding-page">
      <AddingLedge
        out={beside ? { ...wayOut, onOpen: onClose } : null}
        back={cancel}
        wayOn={wayOn}
      >
        <p className="adding-step">{words.step(1)}</p>
        {!beside && question}
      </AddingLedge>
      <main ref={mainRef} className="adding-main outline-none" tabIndex={-1}>
        <CropFrame
          // Another picture does not glide out of the mat of the last one.
          key={picture.chosenAt}
          picture={picture}
          board={board}
          screen={wholeScreen(picture, screen)}
          cropping={cropping}
        />
        <PictureLabel
          picture={picture}
          cropping={cropping}
          offersMats={screen.color !== null}
          waitsOnMat={board.color !== null}
          alike={alike}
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
