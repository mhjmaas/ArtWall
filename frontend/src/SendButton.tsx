import type { ReactNode, Ref } from "react";

interface SendButtonProps {
  /** Names the button where its words are shorter than that. */
  name?: string;
  /** A send is under way, so pressing does nothing. */
  busy?: boolean;
  unavailable?: boolean;
  className?: string;
  onPress: () => void;
  children: ReactNode;
  ref?: Ref<HTMLButtonElement>;
}

/** The one main action for an artwork, with the gallery's red dot. */
export default function SendButton({
  name,
  busy = false,
  unavailable = false,
  className = "",
  onPress,
  children,
  ref,
}: SendButtonProps) {
  // Not really disabled, because that would drop the keyboard focus.
  return (
    <button
      ref={ref}
      type="button"
      className={`button button-filled send-button ${className}`}
      aria-label={name}
      aria-busy={busy}
      aria-disabled={unavailable}
      onClick={() => {
        if (!busy && !unavailable) {
          onPress();
        }
      }}
    >
      <i className="send-dot" aria-hidden="true" />
      <span>{children}</span>
    </button>
  );
}

/** Opens the choice of a mat. Narrow ledges only have room for "Send". */
export function StartSendButton({
  compact = false,
  ...button
}: Pick<SendButtonProps, "onPress" | "ref"> & { compact?: boolean }) {
  return (
    <SendButton {...button} name="Send to Frame">
      Send<span className={compact ? "max-md:hidden" : ""}> to Frame</span>
    </SendButton>
  );
}
