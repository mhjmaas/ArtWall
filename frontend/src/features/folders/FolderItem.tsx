import type { CSSProperties } from "react";
import type { Kind } from "@/lib/completeArtwork";
import { countText, MARKS, type FolderRow } from "./folderList";

interface FolderItemProps {
  row: FolderRow;
  open: boolean;
  onToggle: () => void;
  onMark: (kind: Kind | null) => void;
}

/** One folder: its name and pictures, and what it holds. */
export default function FolderItem({
  row,
  open,
  onToggle,
  onMark,
}: FolderItemProps) {
  const { folder, name, depth, hasFolders } = row;
  const isRoot = folder.path === "";
  return (
    <li className="folder-row" style={{ "--depth": depth } as CSSProperties}>
      <div className="folder-name">
        {hasFolders && (
          <button
            type="button"
            className="folder-open"
            aria-label={`Show folders in ${name}`}
            aria-expanded={open}
            onClick={onToggle}
          >
            <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
              <path d="M6 3l5 5-5 5" />
            </svg>
          </button>
        )}
        <b>{name}</b>
        <span className="folder-count">{countText(folder)}</span>
      </div>
      <div
        className="folder-marks"
        role="group"
        aria-label={`What ${name} holds`}
      >
        {MARKS.map(({ kind, name: markName }) => {
          const chosen = folder.kind === kind;
          // The art root is other until it is marked, which is no folder's doing.
          const followed = chosen && folder.mark === null && !isRoot;
          return (
            <button
              key={kind}
              type="button"
              aria-pressed={chosen}
              data-followed={followed || undefined}
              aria-label={
                followed ? `${markName}, as the folder around it` : undefined
              }
              onClick={() =>
                onMark(chosen && folder.mark === kind && !isRoot ? null : kind)
              }
            >
              {markName}
            </button>
          );
        })}
      </div>
    </li>
  );
}
