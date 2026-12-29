import { useState, type KeyboardEvent, type Ref } from "react";
import { activeFilterList, type ActiveFilter } from "@/features/filters/lib/filterChoices";
import FilterTokens from "./FilterTokens";
import { smallTextWidth } from "@/lib/headingFit";
import { SearchIcon } from "@/components/icons";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { messages } from "@/features/filters/messages";
import { useElementSize } from "@/hooks/useElementSize";
import type { FilterCalls } from "@/lib/nameFilters";
import type { ChangeFilters, FilterState } from "@/lib/wallState";

// As in .search-field and .filter-token.
const TOKEN_TEXT = 15;
const TOKEN_SPACE = 36;
const REST_SPACE = 18;
const TOKEN_MAX = 190;
const GAP = 8;
// The icon, the words, and the space around them.
const FIELD_SPACE = 47;
const WORDS_SPACE = 88;

interface SearchFieldProps {
  filters: FilterState;
  /** What those are called that can end in an ID. */
  called: FilterCalls;
  placeholder: string;
  /** Whether text can be measured. */
  fontsReady: boolean;
  onFiltersChange: ChangeFilters;
  /** The field is being used. */
  onUse: () => void;
  onShowAll: () => void;
  onLastRemoved: () => void;
  /** Go on to the options with the keyboard. */
  onLeaveDown: () => void;
  inputRef: Ref<HTMLInputElement>;
}

/** How many tokens fit in front of the words, with a "+3" for the others. */
function fittingTokens(active: ActiveFilter[], fieldWidth: number): number {
  const room = fieldWidth - FIELD_SPACE - WORDS_SPACE;
  const widths = active.map(({ name }) =>
    Math.min(TOKEN_MAX, smallTextWidth(name, TOKEN_TEXT) + TOKEN_SPACE),
  );
  for (let count = active.length; count > 0; count -= 1) {
    const others = active.length - count;
    const rest = others
      ? smallTextWidth(`+${others}`, TOKEN_TEXT) + REST_SPACE + GAP
      : 0;
    const tokens = widths
      .slice(0, count)
      .reduce((sum, width) => sum + width + GAP, 0);
    if (tokens + rest <= room) {
      return count;
    }
  }
  return 0;
}

/** Search the wall. The filters that are on stand in the field as tokens. */
export default function SearchField({
  filters,
  called,
  placeholder,
  fontsReady,
  onFiltersChange,
  onUse,
  onShowAll,
  onLastRemoved,
  onLeaveDown,
  inputRef,
}: SearchFieldProps) {
  const [field, setField] = useState<HTMLElement | null>(null);
  const { width } = useElementSize(field);
  const words = useMessages(messages);
  const { labels } = useMessages(sharedMessages);
  const active = activeFilterList(filters, labels, called);
  const fitting = fontsReady ? fittingTokens(active, width) : 0;
  const others = active.length - fitting;

  const handleKey = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      onLeaveDown();
    } else if (event.key === "Enter") {
      // Puts away an on-screen keyboard. The wall shows the results already.
      if (window.matchMedia("(pointer: coarse)").matches) {
        event.currentTarget.blur();
      }
    } else if (event.key === "Backspace" && !event.repeat && others === 0) {
      const last = active.at(-1);
      if (last && filters.query === "") {
        onFiltersChange(last.without);
      }
    }
  };

  return (
    <div ref={setField} role="search" className="search-field">
      <SearchIcon className="size-[19px]" />
      <FilterTokens
        active={active.slice(0, fitting)}
        onFiltersChange={onFiltersChange}
        onLastRemoved={onLastRemoved}
      />
      {others > 0 && (
        <button
          type="button"
          className="filter-token"
          aria-label={words.active.showAll(active.length)}
          onClick={onShowAll}
        >
          <span>
            {fitting > 0 ? `+${others}` : words.active.count(others)}
          </span>
        </button>
      )}
      <input
        ref={inputRef}
        id="artwork-query"
        type="search"
        enterKeyHint="search"
        autoComplete="off"
        aria-label={words.search}
        value={filters.query}
        onFocus={onUse}
        onKeyDown={handleKey}
        onChange={(event) => {
          onUse();
          onFiltersChange({ ...filters, query: event.target.value }, true);
        }}
        placeholder={placeholder}
      />
    </div>
  );
}
