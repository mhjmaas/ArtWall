import { useState } from "react";
import FolderItem from "./FolderItem";
import { summaryText, visibleRows } from "./folderList";
import type { FolderMarks } from "./useFolders";

/** The folders of the art root, each marked as art, AI images, or other. */
export default function FoldersPanel({ marks }: { marks: FolderMarks }) {
  const [open, setOpen] = useState<ReadonlySet<string>>(new Set());
  const { folders } = marks;

  if (!folders) {
    return marks.loadError ? (
      <div className="folders-problem" role="alert">
        <p>The folders could not be loaded. {marks.loadError}</p>
        <button type="button" className="button" onClick={marks.reload}>
          Try again
        </button>
      </div>
    ) : (
      <p role="status">Loading folders…</p>
    );
  }

  const toggleOpen = (path: string) => {
    const next = new Set(open);
    if (!next.delete(path)) {
      next.add(path);
    }
    setOpen(next);
  };

  return (
    <>
      <ul
        className="folder-list"
        aria-label="Folders"
        aria-busy={marks.marking}
      >
        {visibleRows(folders.folders, folders.root, open).map((row) => (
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
        {summaryText(folders.summary)}
      </p>
      {marks.markError && (
        <p className="folders-problem" role="alert">
          {marks.markError}
        </p>
      )}
    </>
  );
}
