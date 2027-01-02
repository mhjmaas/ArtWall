import { useState, type RefObject } from "react";
import DrawerBar from "./DrawerBar";
import { drawerTabs } from "./drawerTabContents";
import DrawerTabs from "./DrawerTabs";
import type { DrawerView } from "@/features/filters/lib/drawerView";
import { activeFilterList } from "@/features/filters/lib/filterChoices";
import FilterTokens from "./FilterTokens";
import IconButton from "@/components/IconButton";
import { MATCH_LIMIT } from "./MatchList";
import type { LoadedOptions } from "@/hooks/useFilterOptions";
import { useOptionLists } from "@/features/filters/hooks/useOptionLists";
import { useTitleMatches } from "@/features/filters/hooks/useTitleMatches";
import { useLangOf } from "@/hooks/useLangOf";
import { useMessages } from "@/hooks/useMessages";
import { messages } from "@/features/filters/messages";
import { sharedMessages } from "@/lib/language/messages";
import { reasonOf } from "@/lib/requestErrors";
import { parentOf } from "@/lib/folderPaths";
import type { FilterCalls } from "@/lib/nameFilters";
import type { FilterState } from "@/lib/wallState";

interface FilterDrawerProps {
  id: string;
  filters: FilterState;
  /** What those are called that can end in an ID. */
  called: FilterCalls;
  loaded: LoadedOptions;
  /** Closed for the user already, while it is still seen to go. */
  closing: boolean;
  snapshot: number | null;
  view: DrawerView;
  /** The drawer covers the wall, on a small screen. */
  sheet: boolean;
  /** The drawer is as narrow as a phone. */
  narrow: boolean;
  onFiltersChange: (filters: FilterState) => void;
  /** A search was saved or deleted. */
  onSavedSearchesChange: () => void;
  onViewChange: (change: Partial<DrawerView>) => void;
  /** The words found an option, which is on now, and they are gone. */
  onWordsUsed: () => void;
  onOpenDetail: (artworkId: string) => void;
  onClose: () => void;
  /** Have the Curator curate the works that the filters choose, when it can.
   * Phones have it in the menu only. */
  onCurate?: () => void;
  ref: RefObject<HTMLElement | null>;
}

/** Find filters by tab, above the ledge, while the wall shows what they match. */
export default function FilterDrawer({
  id,
  filters,
  called,
  loaded,
  closing,
  snapshot,
  view,
  sheet,
  narrow,
  onFiltersChange,
  onSavedSearchesChange,
  onViewChange,
  onWordsUsed,
  onOpenDetail,
  onClose,
  onCurate,
  ref,
}: FilterDrawerProps) {
  const { options, error, reload } = loaded;
  const query = filters.query.trim();
  const words = useMessages(messages);
  const sharedWords = useMessages(sharedMessages);
  const langOf = useLangOf();
  const active = activeFilterList(filters, sharedWords.labels, called);
  // Only where to start: what is chosen after that must not move the folders.
  const [startFolder] = useState(() =>
    parentOf(filters.selectedFolders[0] ?? ""),
  );
  const titles = useTitleMatches(filters, MATCH_LIMIT, snapshot);
  const lists = useOptionLists(options, filters, view.order, titles.misspelled);

  const tabs =
    options && lists
      ? drawerTabs({
          options,
          lists,
          titles,
          filters,
          called,
          langOf,
          words,
          sharedWords,
          view,
          sheet,
          narrow,
          startFolder,
          onFiltersChange,
          onViewChange,
          onWordsUsed,
          onOpenDetail,
        })
      : [];
  const currentId = query ? (view.wordsTab ?? "matches") : view.tab;
  const current = tabs.find((tab) => tab.id === currentId);
  const title = !current
    ? words.title
    : current.id === "matches"
      ? words.matches.title(query)
      : words.tabs.names[current.id];

  return (
    <section
      ref={ref}
      id={id}
      className="filter-drawer ledge"
      aria-label={words.drawer}
      tabIndex={-1}
      inert={closing}
      data-closing={closing || undefined}
      data-own-keys
    >
      <div className="drawer-rail">
        {current && (
          <DrawerTabs
            id={id}
            tabs={tabs}
            current={current.id}
            narrow={narrow}
            onOpen={(tab) =>
              onViewChange(
                query || tab === "matches" ? { wordsTab: tab } : { tab },
              )
            }
          />
        )}
      </div>
      <div
        id={`${id}-panel`}
        className="drawer-pane"
        role={current && "tabpanel"}
        aria-labelledby={current && `${id}-${current.id}`}
      >
        <div className="drawer-head">
          <DrawerBar
            title={title}
            filters={filters}
            onFiltersChange={onFiltersChange}
            onSavedSearchesChange={() => {
              reload();
              onSavedSearchesChange();
            }}
            onCurate={narrow ? undefined : onCurate}
          >
            {current?.sortable && (
              <button
                type="button"
                className="text-link"
                onClick={() =>
                  onViewChange({
                    order: view.order === "count" ? "name" : "count",
                    startId: undefined,
                  })
                }
              >
                {words.order[view.order]}
              </button>
            )}
          </DrawerBar>
          {/* Beside the bar, because a question can take the bar's place. */}
          <div className="drawer-close">
            <IconButton name={words.close} size={20} onPress={onClose}>
              <path d="M4 4l12 12M16 4L4 16" />
            </IconButton>
          </div>
        </div>
        {view.allFilters && active.length > 0 && (
          <div
            className="drawer-tokens"
            role="group"
            aria-label={words.active.title}
          >
            <FilterTokens
              active={active}
              onFiltersChange={onFiltersChange}
              onLastRemoved={() => ref.current?.focus()}
            />
          </div>
        )}
        {error && (
          <p className="drawer-note" role="alert">
            {words.notLoaded(reasonOf(error, sharedWords))}{" "}
            <button type="button" className="text-link" onClick={reload}>
              {sharedWords.tryAgain}
            </button>
          </p>
        )}
        {current?.content}
        {!options && !error && (
          <p className="drawer-message" role="status">
            {words.loading}
          </p>
        )}
      </div>
    </section>
  );
}
