import { useId, type ReactNode } from "react";
import IconButton from "@/components/IconButton";
import { useLingering } from "@/hooks/useLingering";
import { useMessages } from "@/hooks/useMessages";
import { usePopup } from "@/hooks/usePopup";
import { messages } from "@/features/wall/messages";

/** The button at the end of the ledge, with a panel of occasional controls that
 * grows out of it. */
export default function WallMenu({
  attention,
  children,
}: {
  /** What the menu has news about, which puts a badge on its button. */
  attention: string | null;
  children: (close: () => void) => ReactNode;
}) {
  const { menu } = useMessages(messages);
  const panelId = useId();
  const { open, toggle, close, areaRef, panelRef, buttonRef, closeOnBlur } =
    usePopup<HTMLDivElement>();
  const closing = useLingering(open, panelRef);

  return (
    <>
      {open && <div className="menu-backdrop" />}
      <div ref={areaRef} onBlur={closeOnBlur}>
        <IconButton
          ref={buttonRef}
          name={menu}
          badge={attention}
          onPress={toggle}
          size={22}
          aria-haspopup="dialog"
          aria-expanded={open}
          aria-controls={open ? panelId : undefined}
        >
          <g fill="currentColor" stroke="none">
            <circle cx="4" cy="11" r="2" />
            <circle cx="11" cy="11" r="2" />
            <circle cx="18" cy="11" r="2" />
          </g>
        </IconButton>
        {(open || closing) && (
          <div
            ref={panelRef}
            id={panelId}
            className="wall-menu menu-panel label-card"
            role="dialog"
            aria-label={menu}
            tabIndex={-1}
            // Closed for the user already, while it is still seen to go: presses reach
            // what is under it.
            inert={closing}
            data-closing={closing || undefined}
            data-own-keys
          >
            {children(close)}
          </div>
        )}
      </div>
    </>
  );
}
