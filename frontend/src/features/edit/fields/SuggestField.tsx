import {
  useId,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type ComponentProps,
  type KeyboardEvent,
} from "react";
import { useMessages } from "@/hooks/useMessages";
import { messages } from "@/features/edit/messages";
import { nameKey, searchable, tidyName, wordFinder } from "@/lib/searchText";

// More than fit, and few enough to draw for every letter that is typed.
const MAX_FOUND = 50;
const NONE: string[] = [];

/** Find names by the rule of the search, those that start with the words first. */
function findNames(names: string[], query: string): string[] {
  const start = searchable(tidyName(query));
  const found = names.filter(wordFinder(query));
  const starting = found.filter((name) => searchable(name).startsWith(start));
  const first = new Set(starting);
  return [...starting, ...found.filter((name) => !first.has(name))];
}

interface SuggestFieldProps extends Pick<
  ComponentProps<"input">,
  | "id"
  | "className"
  | "placeholder"
  | "readOnly"
  | "aria-label"
  | "aria-describedby"
  | "aria-invalid"
  | "autoCapitalize"
  | "enterKeyHint"
> {
  value: string;
  onChange: (value: string) => void;
  /** The names to suggest, in order. */
  names: string[];
  /** Names that are only like what was typed, to suggest after those that have it. */
  alike?: string[];
  /** A name was chosen from the list. Otherwise it is the new value. */
  onChoose?: (name: string) => void;
  /** Only names from the list will do, so a press shows all of them. */
  closed?: boolean;
  /** Offer what was typed as a new name, in these words. */
  addLabel?: (name: string) => string;
  /** Enter was pressed without choosing from the list. */
  onEnter?: () => void;
  onLeave?: () => void;
}

/** A text field that suggests existing names, for the keyboard, mouse, and touch. */
export default function SuggestField({
  value,
  onChange,
  names,
  alike = NONE,
  onChoose = onChange,
  closed = false,
  addLabel,
  onEnter,
  onLeave,
  readOnly,
  ...input
}: SuggestFieldProps) {
  const { suggestions } = useMessages(messages);
  const listId = useId();
  const listRef = useRef<HTMLUListElement>(null);
  // "all" was asked for without typing, whatever is in the field.
  const [shown, setShown] = useState<"none" | "found" | "all">("none");
  // By its name, because more names can arrive while one is active.
  const [activeName, setActiveName] = useState<string | null>(null);

  const options = useMemo(() => {
    if (shown === "none") {
      return [];
    }
    const typed = shown === "all" ? "" : tidyName(value);
    const found = findNames(names, typed);
    const first = closed ? found : found.slice(0, MAX_FOUND);
    // Those for the letters before stay until the next ones arrive.
    const others = shown === "all" ? NONE : alike;
    const listed = [...new Set([...first, ...others])];
    const exact = names.some((name) => nameKey(name) === nameKey(typed));
    if (listed.length === 1 && listed[0] === typed && !addLabel) {
      return [];
    }
    return [
      ...listed.map((name) => ({ name, label: name })),
      ...(addLabel && typed && !exact
        ? [{ name: typed, label: addLabel(typed) }]
        : []),
    ];
  }, [shown, names, alike, value, closed, addLabel]);
  const open = options.length > 0;
  const active = options.findIndex(({ name }) => name === activeName);

  useLayoutEffect(() => {
    // The list may start below what can be seen of the form.
    const list = listRef.current;
    const target = active >= 0 ? list?.children[active] : list;
    target?.scrollIntoView({ block: "nearest" });
  }, [open, active]);

  const close = () => {
    setShown("none");
    setActiveName(null);
  };
  const showAll = () => {
    if (!readOnly) {
      setShown("all");
      setActiveName(
        names.find((name) => nameKey(name) === nameKey(value)) ?? null,
      );
    }
  };
  const choose = (name: string) => {
    onChoose(name);
    close();
  };
  const step = (by: 1 | -1) => {
    if (!open) {
      showAll();
    } else {
      const last = options.length - 1;
      const next = active + by;
      setActiveName(options[next > last ? 0 : next < 0 ? last : next].name);
    }
  };
  const handleKey = (event: KeyboardEvent) => {
    if (event.nativeEvent.isComposing) {
      return;
    }
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      step(event.key === "ArrowDown" ? 1 : -1);
    } else if (event.key === "Enter" && open && active >= 0) {
      event.preventDefault();
      choose(options[active].name);
    } else if (event.key === "Enter" && onEnter) {
      event.preventDefault();
      onEnter();
      close();
    } else if (event.key === "Escape" && open) {
      // So that nothing else closes with it.
      event.preventDefault();
      event.stopPropagation();
      close();
    }
  };

  return (
    <div className="suggest-field">
      <input
        {...input}
        type="text"
        role="combobox"
        aria-autocomplete="list"
        aria-expanded={open}
        aria-controls={open ? listId : undefined}
        aria-activedescendant={
          open && active >= 0 ? `${listId}-${active}` : undefined
        }
        autoComplete="off"
        autoCorrect="off"
        spellCheck={false}
        readOnly={readOnly}
        value={value}
        onChange={(event) => {
          onChange(event.target.value);
          setShown(
            event.target.value.trim() ? "found" : closed ? "all" : "none",
          );
          setActiveName(null);
        }}
        onFocus={({ currentTarget }) => {
          if (closed) {
            currentTarget.select();
          }
        }}
        onClick={closed && shown === "none" ? showAll : undefined}
        onKeyDown={handleKey}
        onBlur={() => {
          close();
          onLeave?.();
        }}
      />
      {open && (
        <ul
          ref={listRef}
          id={listId}
          role="listbox"
          aria-label={suggestions}
          className="suggest-list"
          // The field keeps the focus, and an on-screen keyboard stays.
          onMouseDown={(event) => event.preventDefault()}
        >
          {options.map(({ name, label }, index) => (
            <li
              key={label}
              id={`${listId}-${index}`}
              role="option"
              aria-selected={index === active}
              onClick={() => choose(name)}
            >
              {label}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
