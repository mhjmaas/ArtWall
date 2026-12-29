import { useLayoutEffect, useMemo, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { folderMark, folderOptions, foldersByParent } from "@/features/filters/lib/drawerOptions";
import type { FolderChoice } from "@/lib/filterOptions";
import { ChevronIcon } from "@/components/icons";
import { messages } from "@/features/filters/messages";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import OptionList from "./OptionList";
import { folderName, parentOf } from "@/lib/folderPaths";

interface FolderBrowserProps {
  folders: FolderChoice[];
  selected: string[];
  /** The innermost folder that is open. An empty name is the art root. */
  openFolder: string;
  /** The option to start at, where no other folder says where. */
  startId?: string;
  /** Show one level at a time, with a way back. */
  narrow: boolean;
  rowHeight: number;
  onOpenFolder: (folder: string) => void;
  onToggle: (folder: string) => void;
}

/** A folder and everything around it, from the art root. */
function levelsOf(folder: string): string[] {
  return folder ? [...levelsOf(parentOf(folder)), folder] : [""];
}

/** The folders of the art root, level by level in columns side by side. */
export default function FolderBrowser({
  folders,
  selected,
  openFolder,
  startId,
  narrow,
  rowHeight,
  onOpenFolder,
  onToggle,
}: FolderBrowserProps) {
  const words = useMessages(messages).folders;
  const { artRoot } = useMessages(sharedMessages).labels;
  const columnName = (folder: string) =>
    folder ? folderName(folder) : artRoot;
  const columnsRef = useRef<HTMLDivElement>(null);
  // The folder that was just gone back from, to go on from there.
  const [left, setLeft] = useState<string>();
  const children = useMemo(() => foldersByParent(folders), [folders]);
  // A scan may have removed what was open.
  const levels = levelsOf(openFolder).filter((level) => children.has(level));
  const open = levels.at(-1);
  const shown = narrow ? levels.slice(-1) : levels;

  useLayoutEffect(() => {
    const columns = columnsRef.current;
    if (columns) {
      columns.scrollLeft = columns.scrollWidth;
    }
  }, [open]);

  /** Show other levels, and go on with the keyboard in one of them. */
  const goTo = (folder: string, focused: string) => {
    flushSync(() => onOpenFolder(folder));
    columnsRef.current
      ?.querySelector<HTMLElement>(
        `[data-folder="${CSS.escape(focused)}"] input[tabindex='0']`,
      )
      ?.focus();
  };
  const toggleOpen = (folder: string) => {
    if (levels.includes(folder)) {
      onOpenFolder(parentOf(folder));
    } else {
      goTo(folder, folder);
    }
  };
  const enter = (folder: string) =>
    goTo(levels.includes(folder) ? openFolder : folder, folder);
  const leave = (level: string) => {
    setLeft(level);
    goTo(parentOf(level), parentOf(level));
  };

  return (
    <div ref={columnsRef} className="folder-columns">
      {shown.map((level) => {
        const inner = levels[levels.indexOf(level) + 1];
        const start = inner ?? left;
        const mark = folderMark(level, selected);
        const allIncluded = level !== "" && (mark === "on" || mark === "included");
        return (
          <section
            key={level}
            className="folder-column"
            data-folder={level}
            aria-label={columnName(level)}
          >
            <header className="folder-heading">
              {narrow && level !== "" && (
                <button
                  type="button"
                  className="text-link"
                  onClick={() => leave(level)}
                >
                  <ChevronIcon back />
                  {columnName(parentOf(level))}
                </button>
              )}
              <h3 title={level}>{columnName(level)}</h3>
              {allIncluded && <p>{words.allIncluded}</p>}
            </header>
            <OptionList
              label={words.inside(columnName(level))}
              options={folderOptions(
                children.get(level) ?? [],
                selected,
                false,
                (folder) => children.has(folder),
              )}
              rowHeight={rowHeight}
              onToggle={onToggle}
              onOpen={toggleOpen}
              onEnter={enter}
              openedId={inner && `folder:${inner}`}
              onLeave={level === "" ? undefined : () => leave(level)}
              startId={start ? `folder:${start}` : startId}
            />
          </section>
        );
      })}
    </div>
  );
}
