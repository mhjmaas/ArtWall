import { useMemo, useRef, type ReactNode } from "react";
import EditField from "@/components/EditField";
import type { ShownOrigin } from "@/components/EditField";
import { spellingOf, withName, withoutName } from "@/features/edit/editRules";
import type { AlsoCalled } from "@/lib/nameMatches";
import { nameKey } from "@/lib/searchText";
import SuggestField from "./SuggestField";

interface NamesFieldProps {
  label: string;
  origin: ShownOrigin | null;
  problem: string | undefined;
  names: string[];
  /** What is typed for the next one. */
  typed: string;
  /** Existing names. */
  known: string[];
  /** What they are called in other languages. */
  alsoCalled: ReadonlyMap<string, AlsoCalled>;
  /** What names that do not show stand for, by their keys. */
  meant: ReadonlyMap<string, string>;
  placeholder: string;
  addLabel: (name: string) => string;
  removeLabel: (name: string) => string;
  readOnly: boolean;
  /** What a source has for it. */
  found?: ReactNode;
  onChange: (names: string[], typed: string) => void;
}

/** Names that are added by typing, and taken off one at a time. */
export default function NamesField({
  label,
  origin,
  problem,
  names,
  typed,
  known,
  alsoCalled,
  meant,
  placeholder,
  addLabel,
  removeLabel,
  readOnly,
  found,
  onChange,
}: NamesFieldProps) {
  const boxRef = useRef<HTMLDivElement>(null);
  // Files may repeat a name in several spellings.
  const shown = [
    ...new Map(names.map((name) => [nameKey(name), name])).values(),
  ];
  const suggested = useMemo(() => {
    const added = new Set(names.map(nameKey));
    return known.filter((name) => !added.has(nameKey(name)));
  }, [known, names]);
  const add = (name: string) => {
    const shownName = spellingOf(name, known) ?? meant.get(nameKey(name));
    onChange(withName(names, shownName ?? name, known), "");
  };

  const remove = (name: string, index: number) => {
    // The button goes away, so the focus moves to the one after it, or before it.
    const buttons = boxRef.current?.querySelectorAll("button");
    const next = buttons?.[index + 1] ?? buttons?.[index - 1];
    (next ?? boxRef.current)?.focus();
    onChange(withoutName(names, name), typed);
  };

  return (
    <EditField
      label={label}
      origin={origin}
      problem={problem}
      found={found}
      group
    >
      {(control) => (
        <div
          ref={boxRef}
          className="edit-input edit-names"
          data-invalid={control["aria-invalid"]}
          tabIndex={-1}
        >
          {shown.map((name, index) => (
            <button
              key={nameKey(name)}
              type="button"
              className="edit-name"
              aria-label={removeLabel(name)}
              title={name}
              aria-disabled={readOnly}
              onClick={() => {
                if (!readOnly) {
                  remove(name, index);
                }
              }}
            >
              <span>
                <span className="truncate">{name}</span>
                <svg
                  viewBox="0 0 10 10"
                  className="size-2.5 flex-none"
                  stroke="currentColor"
                  strokeWidth="2"
                  aria-hidden="true"
                >
                  <path d="M1 1l8 8M9 1l-8 8" />
                </svg>
              </span>
            </button>
          ))}
          <SuggestField
            {...control}
            placeholder={placeholder}
            readOnly={readOnly}
            autoCapitalize="none"
            enterKeyHint="enter"
            value={typed}
            names={suggested}
            alsoCalled={alsoCalled}
            addLabel={addLabel}
            onChange={(text) => onChange(names, text)}
            onChoose={add}
            onEnter={() => add(typed)}
            // What is left in the field is meant to be added as well.
            onLeave={() => {
              if (typed) {
                add(typed);
              }
            }}
          />
        </div>
      )}
    </EditField>
  );
}
