import type { ActiveFilter } from "@/features/filters/lib/filterChoices";
import { messages } from "@/features/filters/messages";
import { useMessages } from "@/hooks/useMessages";
import type { FilterState } from "@/lib/wallState";

interface FilterTokensProps {
  active: ActiveFilter[];
  onFiltersChange: (filters: FilterState) => void;
  /** The last one went, so the keyboard has to go on somewhere else. */
  onLastRemoved: () => void;
}

/** Filters that are on. Pressing one takes it off. */
export default function FilterTokens({
  active,
  onFiltersChange,
  onLastRemoved,
}: FilterTokensProps) {
  const words = useMessages(messages).active;
  return active.map(({ id, name, fullName, without }) => (
    <button
      key={id}
      type="button"
      className="filter-token"
      aria-label={words.remove(fullName)}
      title={fullName}
      onClick={({ currentTarget }) => {
        // This token goes, so the keyboard moves on to the one beside it.
        const beside = [
          currentTarget.nextElementSibling,
          currentTarget.previousElementSibling,
        ].find((one) => one instanceof HTMLButtonElement);
        if (beside) {
          beside.focus();
        } else {
          onLastRemoved();
        }
        onFiltersChange(without);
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
  ));
}
