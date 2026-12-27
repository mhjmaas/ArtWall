import { useEffect, useRef, useState, type ReactNode } from "react";
import { errorMessage } from "@/lib/requestErrors";
import { toggleCollection } from "@/features/filters/lib/filterChoices";
import { deleteSearch, savingObstacle } from "@/features/filters/lib/savedSearches";
import SaveSearch from "./SaveSearch";
import { initialFilters, isFiltered, type FilterState } from "@/lib/wallState";

interface DrawerBarProps {
  title: string;
  filters: FilterState;
  /** What else the open tab offers, such as its order. */
  children?: ReactNode;
  onFiltersChange: (filters: FilterState) => void;
  /** The saved searches are not the same any more. */
  onSavedSearchesChange: () => void;
  /** Have the Curator curate the works that the filters choose, when it can. */
  onCurate?: () => void;
}

/** A question that takes the place of the bar for a while. */
type Question = { kind: "name" } | { kind: "delete"; name: string };

const OBSTACLE_ID = "saving-obstacle";

/** The title of a tab, and what to do with the filters that are on. */
export default function DrawerBar({
  title,
  filters,
  children,
  onFiltersChange,
  onSavedSearchesChange,
  onCurate,
}: DrawerBarProps) {
  const [asking, setAsking] = useState<Question | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const barRef = useRef<HTMLDivElement>(null);
  const answeredRef = useRef(false);

  // A question takes the place of the button that asked it, and gives it back.
  useEffect(() => {
    if (asking) {
      answeredRef.current = true;
    } else if (answeredRef.current) {
      answeredRef.current = false;
      if (document.activeElement === document.body) {
        barRef.current?.focus();
      }
    }
  }, [asking]);

  const saved = filters.selectedCollections.filter(
    ({ source }) => source === "saved-search",
  );
  const [deletable] = saved.length === 1 ? saved : [];
  const obstacle = savingObstacle(filters);

  const pointless =
    asking?.kind === "delete"
      ? asking.name !== deletable?.name
      : asking?.kind === "name" && !isFiltered(filters);
  if (pointless) {
    // What this was about is not on any more.
    setAsking(null);
  }

  if (asking?.kind === "name") {
    return (
      <SaveSearch
        filters={filters}
        onSaved={(name) => {
          setAsking(null);
          setNote(`Saved “${name}” to the collections.`);
          onSavedSearchesChange();
        }}
        onCancel={() => setAsking(null)}
      />
    );
  }

  if (asking?.kind === "delete" && deletable) {
    const remove = async () => {
      // Its filter goes first, so that nothing chosen meanwhile is undone.
      setAsking(null);
      onFiltersChange(toggleCollection(filters, deletable));
      try {
        await deleteSearch(deletable.name);
        setNote(`Deleted “${deletable.name}”.`);
      } catch (error: unknown) {
        setNote(
          `“${deletable.name}” could not be deleted. ${errorMessage(error)}`,
        );
      }
      onSavedSearchesChange();
    };
    return (
      <div
        className="drawer-form"
        role="group"
        aria-label="Delete saved search"
        onKeyDown={(event) => {
          if (event.key === "Escape") {
            event.preventDefault();
            setAsking(null);
          }
        }}
      >
        <p className="drawer-form-name">
          <span className="font-bold">
            Delete the saved search “{deletable.name}”?
          </span>{" "}
          Its artworks stay.
        </p>
        <div className="flex gap-2">
          <button
            type="button"
            className="button button-filled"
            onClick={() => void remove()}
          >
            Delete
          </button>
          <button
            type="button"
            className="button"
            autoFocus
            onClick={() => setAsking(null)}
          >
            Keep
          </button>
        </div>
      </div>
    );
  }

  return (
    <div ref={barRef} className="drawer-bar" tabIndex={-1}>
      <h2>{title}</h2>
      <div className="drawer-actions">
        {children}
        {deletable && (
          <button
            type="button"
            className="text-link"
            onClick={() => setAsking({ kind: "delete", name: deletable.name })}
          >
            Delete saved search
          </button>
        )}
        {isFiltered(filters) && (
          <>
            {onCurate && (
              <button type="button" className="text-link" onClick={onCurate}>
                Curate these
              </button>
            )}
            <button
              type="button"
              className="text-link"
              aria-disabled={obstacle !== null}
              aria-describedby={obstacle ? OBSTACLE_ID : undefined}
              onClick={() => {
                if (!obstacle) {
                  setNote(null);
                  setAsking({ kind: "name" });
                }
              }}
            >
              Save as collection
            </button>
            <button
              type="button"
              className="text-link"
              onClick={() => {
                // This button goes, and the keyboard goes on from here.
                barRef.current?.focus();
                onFiltersChange(initialFilters);
              }}
            >
              Clear
            </button>
          </>
        )}
      </div>
      <p className="drawer-note" role="status">
        {note}
      </p>
      {obstacle && (
        <p id={OBSTACLE_ID} className="drawer-note drawer-reason">
          {obstacle}
        </p>
      )}
    </div>
  );
}
