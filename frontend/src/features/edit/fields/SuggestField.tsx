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
import OtherName from "@/components/OtherName";
import { NOT_KNOWN } from "@/lib/language/language";
import {
  nameFinder,
  onScreenFirst,
  type AlsoCalled,
  type NameMatch,
} from "@/lib/nameMatches";
import { nameKey, searchable, tidyName } from "@/lib/searchText";

// More than fit, and few enough to draw for every letter that is typed.
const MAX_FOUND = 50;
const NONE: string[] = [];

interface Suggestion extends NameMatch {
  name: string;
  label: string;
}

/** Find names by the rule of the search: those that start with the words first, and those
 * that only have them in another language last. */
function findNames(
  names: string[],
  alsoCalled: ReadonlyMap<string, AlsoCalled>,
  query: string,
): Suggestion[] {
  const start = searchable(tidyName(query));
  const find = nameFinder(query);
  const starting: Suggestion[] = [];
  const others: Suggestion[] = [];
  for (const name of names) {
    const match = find(name, alsoCalled.get(name));
    if (match) {
      const starts = searchable(name).startsWith(start);
      (starts ? starting : others).push({ ...match, name, label: name });
    }
  }
  return [...starting, ...onScreenFirst(others)];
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
  /** What they are called in other languages, to find them by too. */
  alsoCalled: ReadonlyMap<string, AlsoCalled>;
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
  alsoCalled,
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

  const options = useMemo((): Suggestion[] => {
    if (shown === "none") {
      return [];
    }
    const typed = shown === "all" ? "" : tidyName(value);
    const found = findNames(names, alsoCalled, typed);
    const first = closed ? found : found.slice(0, MAX_FOUND);
    // Those for the letters before stay until the next ones arrive.
    const others = shown === "all" ? NONE : alike;
    const there = new Set(first.map(({ name }) => name));
    const listed: Suggestion[] = [
      ...first,
      ...others
        .filter((name) => !there.has(name))
        .map((name) => ({ name, label: name })),
    ];
    const key = nameKey(typed);
    const exact = names.some(
      (name) =>
        nameKey(name) === key ||
        // The server takes that name for this one. One in a language that nobody told
        // only says what it was called before.
        Object.entries(alsoCalled.get(name) ?? {}).some(
          ([language, other]) =>
            language !== NOT_KNOWN && nameKey(other) === key,
        ),
    );
    if (listed.length === 1 && listed[0].name === typed && !addLabel) {
      return [];
    }
    return [
      ...listed,
      ...(addLabel && typed && !exact
        ? [{ name: typed, label: addLabel(typed) }]
        : []),
    ];
  }, [shown, names, alsoCalled, alike, value, closed, addLabel]);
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
          {options.map(({ name, label, otherName }, index) => (
            <li
              key={label}
              id={`${listId}-${index}`}
              role="option"
              aria-selected={index === active}
              onClick={() => choose(name)}
            >
              {label}
              {otherName && <OtherName {...otherName} />}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
