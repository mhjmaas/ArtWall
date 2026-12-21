import {
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type KeyboardEvent,
} from "react";
import type { FieldControl } from "@/components/EditField";
import type { ModelLink } from "./modelLink";
import { useTyping } from "./useTyping";

const WORDS: Record<ModelLink["state"], string> = {
  none: "Connect first",
  busy: "Looking for models…",
  connected: "Choose a model",
  trouble: "Connect first",
};

interface ModelPickerProps {
  control: FieldControl;
  link: ModelLink;
  /** The model that is chosen, or nothing. */
  value: string;
  onChoose: (name: string) => void;
}

/** The field to choose a model with, from those that the address has. */
export default function ModelPicker({
  control: { id, ...about },
  link,
  value,
  onChoose,
}: ModelPickerProps) {
  const buttonRef = useRef<HTMLButtonElement>(null);
  const listRef = useRef<HTMLUListElement>(null);
  const [open, setOpen] = useState(false);
  // The name that the keyboard is at, which has the focus of the list.
  const [active, setActive] = useState(-1);
  const names = link.state === "connected" ? link.names : [];
  const { find, forget } = useTyping(names);
  const chosen = names.indexOf(value);
  const labelId = `${id}-label`;
  const valueId = `${id}-value`;

  useEffect(() => {
    if (!open) {
      return;
    }
    listRef.current?.focus({ preventScroll: true });
    // A press beside the list does not always take its focus on a touch screen.
    const pressed = ({ target }: PointerEvent) => {
      if (
        target instanceof Node &&
        !listRef.current?.parentElement?.contains(target)
      ) {
        setOpen(false);
      }
    };
    document.addEventListener("pointerdown", pressed);
    return () => document.removeEventListener("pointerdown", pressed);
  }, [open]);

  useLayoutEffect(() => {
    const list = listRef.current;
    // The list may start below what can be seen of the page.
    list?.scrollIntoView({ block: "nearest" });
    list?.children[active < 0 ? chosen : active]?.scrollIntoView({
      block: "nearest",
    });
  }, [open, active, chosen]);

  const show = (at: number) => {
    setActive(at);
    setOpen(true);
  };
  const close = () => {
    setOpen(false);
    buttonRef.current?.focus();
  };
  const choose = (name: string) => {
    onChoose(name);
    close();
  };
  /** Go to the name that a letter stands for, and tell whether it was one. */
  const typed = (event: KeyboardEvent): boolean => {
    if (
      event.key.length !== 1 ||
      event.key === " " ||
      event.ctrlKey ||
      event.metaKey ||
      event.altKey ||
      event.nativeEvent.isComposing
    ) {
      return false;
    }
    const at = active < 0 ? chosen : active;
    const found = find(event.key, at, event.timeStamp);
    show(found < 0 ? at : found);
    return true;
  };

  const handleButtonKey = (event: KeyboardEvent) => {
    forget();
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      show(Math.max(chosen, 0));
    } else if (!typed(event)) {
      return;
    }
    event.preventDefault();
  };

  const handleListKey = (event: KeyboardEvent) => {
    const last = names.length - 1;
    const at = active < 0 ? chosen : active;
    switch (event.key) {
      case "ArrowDown":
        setActive(Math.min(at + 1, last));
        break;
      case "ArrowUp":
        setActive(Math.max(at - 1, 0));
        break;
      case "Home":
        setActive(0);
        break;
      case "End":
        setActive(last);
        break;
      case "Enter":
      case " ":
        if (at >= 0) {
          choose(names[at]);
        }
        break;
      case "Escape":
        // So that nothing else closes with it.
        event.stopPropagation();
        close();
        break;
      case "Tab":
        // The browser goes on from the button.
        close();
        return;
      default:
        if (!typed(event)) {
          return;
        }
    }
    event.preventDefault();
  };

  return (
    <div className="model-choice">
      <button
        ref={buttonRef}
        type="button"
        id={id}
        {...about}
        className="edit-input model-picker"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-labelledby={`${labelId} ${valueId}`}
        data-empty={!value || undefined}
        disabled={link.state !== "connected"}
        onKeyDown={handleButtonKey}
        // The list keeps the focus, so that the press closes it and not the blur.
        onMouseDown={(event) => open && event.preventDefault()}
        onClick={(event) => {
          if (open) {
            close();
          } else {
            // The keyboard starts at a name, and a pointer at none.
            show(event.detail === 0 ? Math.max(chosen, 0) : -1);
          }
        }}
      >
        <span id={valueId}>{value || WORDS[link.state]}</span>
        <svg
          width="14"
          height="14"
          viewBox="0 0 16 16"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          aria-hidden="true"
        >
          <path d="M2 5l6 6 6-6" />
        </svg>
      </button>
      {open && (
        <ul
          ref={listRef}
          role="listbox"
          tabIndex={-1}
          aria-labelledby={labelId}
          aria-activedescendant={active < 0 ? undefined : `${id}-${active}`}
          className="model-names"
          onKeyDown={handleListKey}
          onBlur={() => setOpen(false)}
        >
          {names.map((name, index) => (
            <li
              key={name}
              id={`${id}-${index}`}
              role="option"
              aria-selected={name === value}
              data-active={index === active || undefined}
              onClick={() => choose(name)}
            >
              {name}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
