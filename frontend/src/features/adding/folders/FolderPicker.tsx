import {
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import { ChevronIcon, SearchIcon } from "@/components/icons";
import { folderRows, foldersAround, markName } from "./folderTree";
import type { FolderToChoose } from "@/features/adding/savingApi";
import type { FoldersToChoose } from "./useFoldersToChoose";

const STEPS: Partial<Record<string, number>> = { ArrowDown: 1, ArrowUp: -1 };

interface FolderPickerProps {
  list: FoldersToChoose;
  /** The one that is chosen in the list, which is used only once that is confirmed. */
  chosen: FolderToChoose | null;
  onChoose: (folder: FolderToChoose) => void;
  onCancel: () => void;
  foot: ReactNode;
}

/** The folders of the art root, in the place of the form. */
export default function FolderPicker({
  list,
  chosen,
  onChoose,
  onCancel,
  foot,
}: FolderPickerProps) {
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState<ReadonlySet<string>>(
    () => new Set(chosen ? foldersAround(chosen.path) : []),
  );
  const cardRef = useRef<HTMLElement>(null);
  const searchRef = useRef<HTMLInputElement>(null);
  const listRef = useRef<HTMLUListElement>(null);
  const { folders, error } = list;
  const rows = folders && folderRows(folders, open, query);

  useLayoutEffect(() => {
    window.scrollTo(0, 0);
    // On a touch screen, a keyboard would cover the list.
    const touch = window.matchMedia("(pointer: coarse)").matches;
    (touch ? cardRef : searchRef).current?.focus({ preventScroll: true });
  }, []);
  const loaded = folders !== null;
  useEffect(() => {
    listRef.current
      ?.querySelector('[aria-pressed="true"]')
      ?.scrollIntoView({ block: "nearest" });
  }, [loaded]);

  const setFolderOpen = (path: string, isOpen: boolean) => {
    const next = new Set(open);
    if (isOpen) {
      next.add(path);
    } else {
      next.delete(path);
    }
    setOpen(next);
  };

  const followKeys = (event: KeyboardEvent) => {
    if (event.key === "Escape") {
      // Also in the search field, which the browser would only empty.
      event.preventDefault();
      event.stopPropagation();
      onCancel();
      return;
    }
    const step = STEPS[event.key];
    const { target } = event;
    if (!step || !(target instanceof HTMLElement)) {
      return;
    }
    const all = [
      ...(listRef.current?.querySelectorAll<HTMLElement>(".folder-choice") ??
        []),
    ];
    const at = all.findIndex((one) =>
      one.parentElement?.contains(target),
    );
    if (at === -1 && target !== searchRef.current) {
      return;
    }
    // From the first one, up leads back to the search.
    const next = at + step < 0 ? searchRef.current : all[at + step];
    if (next) {
      event.preventDefault();
      next.focus();
    }
  };

  return (
    <section
      ref={cardRef}
      className="adding-card folder-picker label-card outline-none"
      aria-label="Choose a folder"
      tabIndex={-1}
      data-from="right"
      onKeyDown={followKeys}
    >
      <h1>Choose a folder</h1>
      <div className="search-field" role="search">
        <SearchIcon className="size-[18px]" />
        <input
          ref={searchRef}
          type="search"
          aria-label="Find a folder"
          placeholder="Find a folder"
          autoComplete="off"
          value={query}
          onChange={({ target }) => setQuery(target.value)}
        />
      </div>
      {error && (
        <div role="alert" className="folder-list-problem">
          <p>The folders could not be loaded. {error}</p>
          <button type="button" className="button" onClick={list.reload}>
            Try again
          </button>
        </div>
      )}
      {!rows && !error && (
        <p role="status" className="adding-say appears-delayed">
          Loading your folders…
        </p>
      )}
      {rows && (
        <>
          <p role="status" className="adding-say folder-nothing">
            {rows.length === 0 && `No folder is called “${query.trim()}”.`}
          </p>
          <ul ref={listRef} className="folder-choices" aria-label="Folders">
            {rows.map(({ folder, name, note, depth, hasFolders }) => {
              const { path, count, mark, kind } = folder;
              const isChosen = path === chosen?.path;
              const isOpen = open.has(path);
              return (
                <li key={path}>
                  <div
                    className="folder-line"
                    style={{ paddingInlineStart: `${depth * 34}px` }}
                  >
                    {hasFolders ? (
                      <button
                        type="button"
                        className="folder-twist"
                        aria-label={`Show folders in ${name}`}
                        aria-expanded={isOpen}
                        onClick={() => setFolderOpen(path, !isOpen)}
                      >
                        <ChevronIcon />
                      </button>
                    ) : (
                      path !== "" &&
                      !query.trim() && <span className="folder-no-twist" />
                    )}
                    <button
                      type="button"
                      className="folder-choice"
                      aria-pressed={isChosen}
                      onClick={() => {
                        onChoose(folder);
                        if (hasFolders) {
                          setFolderOpen(path, true);
                        }
                      }}
                    >
                      <b>
                        {name}
                        {note && <small>{note}</small>}
                      </b>
                      <span className="folder-works">
                        {count?.toLocaleString("en")}
                      </span>
                      {(mark || !path || isChosen) && (
                        <span className="folder-kind">{markName(kind)}</span>
                      )}
                    </button>
                  </div>
                </li>
              );
            })}
          </ul>
        </>
      )}
      {foot}
    </section>
  );
}
