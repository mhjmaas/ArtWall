import type { Ref } from "react";
import type { Frames } from "@/hooks/useFrames";
import { useMessages } from "@/hooks/useMessages";
import { usePopup } from "@/hooks/usePopup";
import FrameChoice from "./FrameChoice";
import { messages } from "./messages";
import SendButton from "./SendButton";

interface StartSendingProps {
  artworkId: string;
  frames: Frames;
  /** On a ledge, where narrow ones only have room for "Send". */
  compact?: boolean;
  /** Open the choice of a mat. */
  onPress: () => void;
  /** Another Frame is the favorite now. */
  onChosen: () => void;
  ref?: Ref<HTMLButtonElement>;
}

/** Sends to the favorite Frame. With several, it names that one, and a chevron at
 * its side leads to the others. */
export default function StartSending({
  artworkId,
  frames,
  compact = false,
  onPress,
  onChosen,
  ref,
}: StartSendingProps) {
  const words = useMessages(messages).button;
  const { favorite } = frames;
  const popup = usePopup<HTMLElement>();
  const again = favorite?.shows?.id === artworkId;
  const wide = compact ? "max-md:hidden" : "";
  const short = compact && <span className="md:hidden">{words.send}</span>;
  if (!favorite || frames.frames.length < 2) {
    return again ? (
      <SendButton ref={ref} onPress={onPress}>
        {words.again}
      </SendButton>
    ) : (
      <SendButton ref={ref} onPress={onPress} name={words.toFrame}>
        {short}
        <span className={wide}>{words.toFrame}</span>
      </SendButton>
    );
  }
  return (
    <div
      ref={popup.areaRef}
      className="send-split"
      onBlur={popup.closeOnBlur}
    >
      <SendButton
        ref={ref}
        onPress={onPress}
        name={(again ? words.againToNamed : words.toNamed)(favorite.name)}
      >
        {short}
        <span className={`send-to ${wide}`}>
          <small>{again ? words.againTo : words.to}</small> {favorite.name}
        </span>
      </SendButton>
      <button
        ref={popup.buttonRef}
        type="button"
        className="button button-filled send-chevron"
        aria-label={words.chooseAnother}
        aria-haspopup="dialog"
        aria-expanded={popup.open}
        onClick={() => {
          if (!popup.open) {
            // It opens at once, and tells what each one answers as it comes.
            frames.checkAll();
          }
          popup.toggle();
        }}
      >
        <svg
          viewBox="0 0 16 16"
          className="size-4"
          fill="none"
          stroke="currentColor"
          strokeWidth="2.2"
          aria-hidden="true"
        >
          <path d="M2 5l6 6 6-6" />
        </svg>
      </button>
      {popup.open && (
        <FrameChoice
          ref={popup.panelRef}
          frames={frames}
          onClose={popup.close}
          onChosen={onChosen}
        />
      )}
    </div>
  );
}
