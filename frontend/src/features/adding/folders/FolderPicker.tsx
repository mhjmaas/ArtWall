import {
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import { ChevronIcon, SearchIcon } from "@/components/icons";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { reasonOf } from "@/lib/requestErrors";
import NewFolderEntry from "./NewFolderEntry";
import type { PickingFolder } from "./usePickingFolder";
import { folderRows, foldersAround } from "./folderTree";
import { messages } from "./messages";
import type { FoldersToChoose } from "./useFoldersToChoose";

const STEPS: Partial<Record<string, number>> = { ArrowDown: 1, ArrowUp: -1 };

/** How far the names start in the list, and in each folder inside another, in pixels. */
const NAME_INDENT = 10;
const STEP_INDENT = 34;

interface FolderPickerProps {
  list: FoldersToChoose;
  picking: PickingFolder;
  /** Of an on-screen keyboard, or undefined without one. */
  keyboardHeight: string | undefined;
  foot: ReactNode;
}

/** The folders of the art root, in the place of the form. */
export default function FolderPicker({
  list,
  picking,
  keyboardHeight,
  foot,
}: FolderPickerProps) {
  const shared = useMessages(sharedMessages);
  const words = useMessages(messages);
  const { chosen } = picking;
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState<ReadonlySet<string>>(
    () => new Set(chosen ? foldersAround(chosen.path) : []),
  );
  const cardRef = useRef<HTMLElement>(null);
  const searchRef = useRef<HTMLInputElement>(null);
  const listRef = useRef<HTMLUListElement>(null);
  const { folders, error } = list;
  const rows = folders && folderRows(folders, open, query, words);
  const parent = chosen?.path ?? "";
  const newFolder = (indent: number) => (
    <NewFolderEntry
      parent={parent}
      naming={picking.naming}
      onUse={picking.use}
      indent={indent}
      keyboardHeight={keyboardHeight}
    />
  );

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
      picking.close();
      return;
    }
    const step = STEPS[event.key];
    const { target } = event;
    if (!step || !(target instanceof HTMLElement)) {
      return;
    }
    const all = [
      ...(listRef.current?.querySelectorAll<HTMLElement>(
        ".folder-choice, .new-folder-start",
      ) ??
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
      aria-label={words.choose}
      tabIndex={-1}
      onKeyDown={followKeys}
    >
      <h1>{words.choose}</h1>
      <div className="search-field" role="search">
        <SearchIcon className="size-[18px]" />
        <input
          ref={searchRef}
          type="search"
          aria-label={words.find}
          placeholder={words.find}
          autoComplete="off"
          value={query}
          onChange={({ target }) => setQuery(target.value)}
        />
      </div>
      {error && (
        <div role="alert" className="folder-list-problem">
          <p>{words.notLoaded(reasonOf(error, shared))}</p>
          <button type="button" className="button" onClick={list.reload}>
            {shared.tryAgain}
          </button>
        </div>
      )}
      {!rows && !error && (
        <p role="status" className="adding-say appears-delayed">
          {words.loading}
        </p>
      )}
      {rows && (
        <>
          <p role="status" className="adding-say folder-nothing">
            {rows.length === 0 && words.noneCalled(query.trim())}
          </p>
          <ul ref={listRef} className="folder-choices" aria-label={words.list}>
            {/* A search, or a folder that was closed, can hide the one that it goes in. */}
            {!rows.some(({ folder }) => folder.path === parent) && (
              <li>{newFolder(NAME_INDENT)}</li>
            )}
            {rows.map(({ folder, name, note, depth, hasFolders }) => {
              const { path, count, mark, kind } = folder;
              const isChosen = path === chosen?.path;
              const isOpen = open.has(path);
              return (
                <li key={path}>
                  <div
                    className="folder-line"
                    style={{ paddingInlineStart: `${depth * STEP_INDENT}px` }}
                  >
                    {hasFolders ? (
                      <button
                        type="button"
                        className="folder-twist"
                        aria-label={words.showIn(name)}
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
                        picking.choose(folder);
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
                        {count !== null && words.count(count)}
                      </span>
                      {(mark || !path || isChosen) && (
                        <span className="folder-kind">{kind ? shared.labels.kinds[kind] : words.noMark}</span>
                      )}
                    </button>
                  </div>
                  {path === parent &&
                    newFolder(
                      NAME_INDENT +
                        (path && !query.trim() ? (depth + 1) * STEP_INDENT : 0),
                    )}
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
