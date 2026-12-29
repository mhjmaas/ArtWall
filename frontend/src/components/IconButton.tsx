import { useId, type ComponentProps, type ReactNode } from "react";

interface IconButtonProps
  extends Pick<
    ComponentProps<"button">,
    "ref" | "aria-expanded" | "aria-haspopup" | "aria-controls"
  > {
  /** Names the button, also as its tooltip. */
  name: string;
  unavailable?: boolean;
  /** Says why it is unavailable, as its tooltip and its description. */
  reason?: string | null;
  /** What was asked with it is on its way, so a ring turns in the place of the icon. */
  busy?: boolean;
  /** Puts a badge on the button, and is its meaning. */
  badge?: string | null;
  onPress: () => void;
  /** The shapes of the icon, drawn in a square with sides of this many pixels. */
  size: number;
  children: ReactNode;
}

/** A ledge button that is an icon alone. */
export default function IconButton({
  name,
  unavailable = false,
  reason,
  busy = false,
  badge,
  onPress,
  size,
  children,
  ...opens
}: IconButtonProps) {
  const badgeId = useId();
  // Not really disabled, because that would drop the keyboard focus on arriving
  // at the last step.
  return (
    <button
      {...opens}
      type="button"
      className="button button-icon border-0"
      aria-label={name}
      aria-describedby={badge ? badgeId : undefined}
      aria-disabled={unavailable}
      aria-busy={busy || undefined}
      title={reason ?? (badge ? `${name}. ${badge}` : name)}
      onClick={() => {
        if (!unavailable) {
          onPress();
        }
      }}
    >
      {busy ? (
        <span className="connection-ring" aria-hidden="true" />
      ) : (
        <svg
          viewBox={`0 0 ${size} ${size}`}
          width={size}
          height={size}
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          aria-hidden="true"
        >
          {children}
        </svg>
      )}
      {badge && (
        <>
          <span className="button-badge" aria-hidden="true">
            !
          </span>
          <span id={badgeId} className="sr-only">
            {badge}
          </span>
        </>
      )}
    </button>
  );
}
