import { useEffect, useRef, type ReactNode } from "react";
import CardFoot from "@/components/CardFoot";
import FramedPicture from "@/components/FramedPicture";
import { useMediaQuery } from "@/hooks/useMediaQuery";
import { useMessages } from "@/hooks/useMessages";
import { usePageKeys } from "@/lib/keyboard";
import { sharedMessages } from "@/lib/language/messages";
import AddingLedge, { type WayOut } from "./AddingLedge";
import DropOnStep from "./dropping/DropOnStep";
import { messages } from "./language/messages";
import { BESIDE, BLACK_FINISH } from "./steps";

interface StepWithoutPictureProps {
  wayOut: WayOut;
  /** The main button. */
  wayOn: ReactNode;
  /** A file was dropped on the page. */
  onDrop: (file: File) => void;
  onClose: () => void;
  /** What the label says. */
  children: ReactNode;
}

/** The first step while there is no picture: an empty Frame, and a label. */
export default function StepWithoutPicture({
  wayOut,
  wayOn,
  onDrop,
  onClose,
  children,
}: StepWithoutPictureProps) {
  const { forms } = useMessages(sharedMessages);
  const words = useMessages(messages);
  const mainRef = useRef<HTMLElement>(null);
  const beside = useMediaQuery(BESIDE);
  usePageKeys({ Escape: onClose });
  useEffect(() => mainRef.current?.focus({ preventScroll: true }), []);
  const cancel = (
    <button type="button" className="button" onClick={onClose}>
      {forms.cancel}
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
        <section className="adding-label label-card" aria-label={words.picture}>
          <div className="adding-words">{children}</div>
          {beside && (
            <CardFoot>
              {cancel}
              {wayOn}
            </CardFoot>
          )}
        </section>
      </main>
      <DropOnStep take={onDrop} />
    </div>
  );
}
