import { useId, type ReactNode } from "react";
import IconButton from "@/components/IconButton";
import { usePopup } from "@/hooks/usePopup";

/** A titled part of the menu. */
export function MenuSection({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <section className="menu-section">
      <h2>{title}</h2>
      {children}
    </section>
  );
}

/** The button at the end of the ledge, with a panel of occasional controls. */
export default function WallMenu({
  attention,
  children,
}: {
  /** What the menu has news about, which puts a badge on its button. */
  attention: string | null;
  children: ReactNode;
}) {
  const panelId = useId();
  const { open, toggle, areaRef, panelRef, buttonRef, closeOnBlur } =
    usePopup<HTMLDivElement>();

  return (
    <>
      {open && <div className="menu-backdrop" />}
      <div ref={areaRef} onBlur={closeOnBlur}>
        <IconButton
          ref={buttonRef}
          name="Wall settings"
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
        {open && (
          <div
            ref={panelRef}
            id={panelId}
            className="wall-menu label-card"
            role="dialog"
            aria-label="Wall settings"
            tabIndex={-1}
            data-own-keys
          >
            {children}
          </div>
        )}
      </div>
    </>
  );
}
