import { useState } from "react";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { reasonOf } from "@/lib/requestErrors";
import FolderItem from "./FolderItem";
import { visibleRows } from "./folderList";
import { messages } from "./messages";
import type { FolderMarks } from "./useFolders";

/** The folders of the art root, each marked as art, AI images, or other. */
export default function FoldersPanel({ marks }: { marks: FolderMarks }) {
  const words = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const [open, setOpen] = useState<ReadonlySet<string>>(new Set());
  const { folders } = marks;

  if (!folders) {
    return marks.loadError ? (
      <div className="folders-problem" role="alert">
        <p>{words.notLoaded(reasonOf(marks.loadError, shared))}</p>
        <button type="button" className="button" onClick={marks.reload}>
          {words.tryAgain}
        </button>
      </div>
    ) : (
      <p role="status">{words.loading}</p>
    );
  }

  const toggleOpen = (path: string) => {
    const next = new Set(open);
    if (!next.delete(path)) {
      next.add(path);
    }
    setOpen(next);
  };

  const rows = visibleRows(
    folders.folders,
    words.artRoot(folders.root),
    open,
  );
  return (
    <>
      <ul
        className="folder-list"
        aria-label={words.list}
        aria-busy={marks.marking}
      >
        {rows.map((row) => (
          <FolderItem
            key={row.folder.path}
            row={row}
            open={open.has(row.folder.path)}
            onToggle={() => toggleOpen(row.folder.path)}
            onMark={(kind) => marks.mark(row.folder.path, kind)}
          />
        ))}
      </ul>
      <p className="folders-summary" role="status">
        {words.summary(folders.summary)}
      </p>
      {marks.markError && (
        <p className="folders-problem" role="alert">
          {words.notMarked(reasonOf(marks.markError, shared))}
        </p>
      )}
    </>
  );
}
