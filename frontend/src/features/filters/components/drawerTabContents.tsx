/** The tabs of the filter drawer, with the options in each. */

import type { ReactNode } from "react";
import type { TabSummary } from "./DrawerTabs";
import { folderOptions, type Option } from "@/features/filters/lib/drawerOptions";
import type { DrawerView } from "@/features/filters/lib/drawerView";
import {
  activeFilterList,
  toggleCollection,
  toggleFavorites,
  toggleFolder,
  toggleKind,
  toggleName,
  toggleStatus,
  type ListedKind,
  type NamedKind,
} from "@/features/filters/lib/filterChoices";
import type { CollectionOption } from "@/lib/api";
import type { FilterOptions } from "@/lib/filterOptions";
import FolderBrowser from "./FolderBrowser";
import { matchColumns } from "./matchColumns";
import MatchList, { type MatchColumn } from "./MatchList";
import OptionList from "./OptionList";
import OptionRow from "./OptionRow";
import type { OptionLists } from "@/features/filters/hooks/useOptionLists";
import type { TitleMatches } from "@/features/filters/hooks/useTitleMatches";
import type { FilterWords } from "@/features/filters/messages";
import type { SharedMessages } from "@/lib/language/messages";
import { parentOf } from "@/lib/folderPaths";
import type { FilterCalls } from "@/lib/nameFilters";
import type { FilterState } from "@/lib/wallState";

/** One kind of filter. Another kind needs one more of these. */
export interface DrawerTab extends TabSummary {
  sortable: boolean;
  content: ReactNode;
}

interface TabsProps {
  options: FilterOptions;
  lists: OptionLists;
  titles: TitleMatches;
  filters: FilterState;
  /** What those are called that can end in an ID. */
  called: FilterCalls;
  langOf: (language: string) => string | undefined;
  words: FilterWords;
  sharedWords: SharedMessages;
  view: DrawerView;
  sheet: boolean;
  narrow: boolean;
  /** The folder to open until another one is opened. */
  startFolder: string;
  onFiltersChange: (filters: FilterState) => void;
  onViewChange: (change: Partial<DrawerView>) => void;
  onWordsUsed: () => void;
  onOpenDetail: (artworkId: string) => void;
}

/** List the tabs: one for each kind, after what the words match of all of them. */
export function drawerTabs({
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
}: TabsProps): DrawerTab[] {
  const { labels } = sharedWords;
  const query = filters.query.trim();
  const active = activeFilterList(filters, labels, called);
  const rowHeight = sheet ? 48 : 44;

  /** Change a filter. Words that found an option have done their work then. */
  const choose = (next: FilterState, change?: Partial<DrawerView>) => {
    const chosen = activeFilterList(next, labels, called).find((filter) =>
      active.every((other) => other.id !== filter.id),
    );
    if (!query || !chosen) {
      onFiltersChange(next);
      return;
    }
    onFiltersChange({ ...next, query: "" });
    onViewChange({
      tab: chosen.kind,
      wordsTab: null,
      startId: chosen.id,
      ...change,
    });
    onWordsUsed();
  };
  const toggles = {
    favorites: () => choose(toggleFavorites(filters)),
    collection: (collection: CollectionOption) =>
      choose(toggleCollection(filters, collection)),
    folder: (folder: string) =>
      choose(toggleFolder(filters, folder), { openFolder: parentOf(folder) }),
    name: (kind: NamedKind) => (name: string) =>
      choose(toggleName(filters, kind, name)),
  };

  const optionList = <T,>(
    kind: ListedKind,
    found: Option<T>[],
    onToggle: (value: T) => void,
  ) =>
    found.length > 0 ? (
      <OptionList
        key={`${kind} ${view.order} ${query}`}
        label={words.tabs.names[kind]}
        options={found}
        rowHeight={rowHeight}
        startId={view.startId}
        onToggle={onToggle}
      />
    ) : (
      <p className="drawer-message">
        {query
          ? words.options.noneMatch(kind, query)
          : words.options.none(kind)}
      </p>
    );

  const folderTab =
    query || options.folders.length === 0 ? (
      optionList(
        "folders",
        folderOptions(lists.folders, filters.selectedFolders, true),
        toggles.folder,
      )
    ) : (
      <FolderBrowser
        folders={options.folders}
        selected={filters.selectedFolders}
        openFolder={view.openFolder ?? startFolder}
        startId={view.startId}
        narrow={narrow}
        rowHeight={rowHeight}
        onOpenFolder={(openFolder) => onViewChange({ openFolder })}
        onToggle={toggles.folder}
      />
    );

  const named = (kind: NamedKind, sortable: boolean): DrawerTab => ({
    id: kind,
    count: lists[kind].length,
    sortable,
    content: optionList(kind, lists[kind], toggles.name(kind)),
  });
  const kinds: DrawerTab[] = [
    {
      id: "collections",
      count: lists.collections.length,
      sortable: true,
      content: (
        <>
          {lists.favorites && (
            <div className="option favorites-option">
              <OptionRow
                option={lists.favorites}
                onToggle={toggles.favorites}
              />
            </div>
          )}
          {optionList("collections", lists.collections, toggles.collection)}
        </>
      ),
    },
    {
      id: "folders",
      count: lists.folders.length,
      sortable: false,
      content: folderTab,
    },
    named("artists", true),
    named("styles", true),
    named("years", false),
    named("tags", true),
    {
      id: "status",
      count: lists.kinds.length + lists.statuses.length,
      sortable: false,
      content: (
        <MatchList
          columns={[
            fixedColumn(words.matches.kind, lists.kinds, (kind) =>
              choose(toggleKind(filters, kind)),
            ),
            fixedColumn(words.matches.curation, lists.statuses, (status) =>
              choose(toggleStatus(filters, status)),
            ),
          ]}
        />
      ),
    },
  ];
  if (!query) {
    return kinds;
  }
  const columns = matchColumns({
    lists,
    titles,
    filters,
    langOf,
    words,
    sharedWords,
    toggles,
    onShowAll: (wordsTab) => onViewChange({ wordsTab }),
    onOpenDetail,
  });
  return [
    {
      id: "matches",
      count: columns.reduce((sum, { total = 0 }) => sum + total, 0),
      sortable: false,
      content:
        columns.length > 0 ? (
          <MatchList columns={columns} />
        ) : (
          <p className="drawer-message appears" role="status">
            {titles.loading
              ? words.matches.lookingForTitles
              : words.matches.none(query)}
          </p>
        ),
    },
    ...kinds,
  ];
}

/** A column of every option of a kind, in their own order. */
function fixedColumn<T>(
  title: string,
  options: Option<T>[],
  onToggle: (value: T) => void,
): MatchColumn {
  return {
    title,
    rows: options.map((option) => ({
      id: option.id,
      content: (focus) => (
        <OptionRow option={option} onToggle={onToggle} {...focus} />
      ),
    })),
  };
}
