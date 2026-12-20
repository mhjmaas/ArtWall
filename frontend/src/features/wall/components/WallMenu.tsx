import {
  useCallback,
  useEffect,
  useId,
  useRef,
  useState,
  type ReactNode,
} from "react";
import IconButton from "@/components/IconButton";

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
  const [open, setOpen] = useState(false);
  const panelId = useId();
  const menuRef = useRef<HTMLDivElement>(null);
  const panelRef = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);

  const close = useCallback(() => {
    const { activeElement } = document;
    setOpen(false);
    // Something else that was pressed keeps the focus.
    if (
      activeElement === document.body ||
      menuRef.current?.contains(activeElement)
    ) {
      buttonRef.current?.focus();
    }
  }, []);

  useEffect(() => {
    if (!open) {
      return;
    }
    panelRef.current?.focus();
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        // So that nothing else closes with it.
        event.preventDefault();
        event.stopPropagation();
        close();
      }
    };
    const closeOutside = (event: MouseEvent) => {
      if (menuRef.current && !event.composedPath().includes(menuRef.current)) {
        close();
      }
    };
    window.addEventListener("keydown", closeOnEscape, { capture: true });
    window.addEventListener("click", closeOutside);
    return () => {
      window.removeEventListener("keydown", closeOnEscape, { capture: true });
      window.removeEventListener("click", closeOutside);
    };
  }, [open, close]);

  return (
    <>
      {open && <div className="menu-backdrop" />}
      <div
        ref={menuRef}
        onBlur={({ currentTarget, relatedTarget }) => {
          // The keyboard went on to something that the panel might cover.
          if (relatedTarget && !currentTarget.contains(relatedTarget)) {
            setOpen(false);
          }
        }}
      >
        <IconButton
          ref={buttonRef}
          name="Wall settings"
          badge={attention}
          onPress={() => (open ? close() : setOpen(true))}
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
