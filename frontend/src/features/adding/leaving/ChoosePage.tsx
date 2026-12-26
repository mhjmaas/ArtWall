import { useEffect, useRef } from "react";
import CardFoot from "@/components/CardFoot";
import FramedPicture from "@/components/FramedPicture";
import { useMediaQuery } from "@/hooks/useMediaQuery";
import { usePageKeys } from "@/lib/keyboard";
import AddingLedge from "@/features/adding/AddingLedge";
import { TRYING_AGAIN } from "@/features/adding/problems";
import { BESIDE, BLACK_FINISH } from "@/features/adding/steps";
import type { Search } from "@/features/adding/usePictureToAdd";

interface ChoosePageProps {
  search: Search;
  wallHref: string;
  /** Open the choice of a file. */
  onChoose: () => void;
  onClose: () => void;
}

/** The first step without a picture: while the server is asked for the one from before,
 * and when that is gone, because the choice of a file only opens after a press. */
export default function ChoosePage({
  search,
  wallHref,
  onChoose,
  onClose,
}: ChoosePageProps) {
  const mainRef = useRef<HTMLElement>(null);
  const beside = useMediaQuery(BESIDE);
  usePageKeys({ Escape: onClose });
  useEffect(() => mainRef.current?.focus({ preventScroll: true }), []);
  const canChoose = search !== "asking";
  const cancel = (
    <button type="button" className="button" onClick={onClose}>
      Cancel
    </button>
  );
  const choose = canChoose && (
    <button type="button" className="button button-filled" onClick={onChoose}>
      Choose a picture
    </button>
  );
  return (
    <div className="wall-surface adding-page">
      <AddingLedge
        wall={beside ? { href: wallHref, onOpen: onClose } : null}
        back={cancel}
        wayOn={choose}
      >
        <p className="adding-step">Step 1 of 2</p>
      </AddingLedge>
      <main ref={mainRef} className="adding-main outline-none" tabIndex={-1}>
        <div className="adding-frame">
          <FramedPicture
            className="adding-picture"
            artwork={{
              sha256: BLACK_FINISH,
              width: 16,
              height: 9,
              orientation: null,
            }}
            state="loading"
            image={{ alt: "" }}
          />
        </div>
        <section className="adding-label label-card" aria-label="Your picture">
          <div className="adding-words">
            <h1>Your picture</h1>
            <p role="status">
              {search === "trying"
                ? TRYING_AGAIN
                : canChoose && "Choose the picture that you want to add."}
            </p>
          </div>
          {beside && (
            <CardFoot>
              {cancel}
              {choose}
            </CardFoot>
          )}
        </section>
      </main>
    </div>
  );
}
