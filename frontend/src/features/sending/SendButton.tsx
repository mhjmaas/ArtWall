import type { ReactNode, Ref } from "react";

interface SendButtonProps {
  /** Names the button where its words are shorter than that. */
  name?: string;
  /** A send is under way, so pressing does nothing. */
  busy?: boolean;
  unavailable?: boolean;
  /** The red dot, which goes where the artwork goes. */
  dot?: boolean;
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
  dot = true,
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
      {dot && <i className="send-dot" aria-hidden="true" />}
      <span className="send-words">{children}</span>
    </button>
  );
}
