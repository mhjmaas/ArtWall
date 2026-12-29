import type { CSSProperties } from "react";
import MarkChoice from "@/components/MarkChoice";
import { useMessages } from "@/hooks/useMessages";
import type { Kind } from "@/lib/completeArtwork";
import type { FolderRow } from "./folderList";
import { messages } from "./messages";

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
  const words = useMessages(messages);
  const { folder, name, depth, hasFolders } = row;
  const isRoot = folder.path === "";
  return (
    <li className="folder-row" style={{ "--depth": depth } as CSSProperties}>
      <div className="folder-name">
        {hasFolders && (
          <button
            type="button"
            className="folder-open"
            aria-label={words.showFolders(name)}
            aria-expanded={open}
            onClick={onToggle}
          >
            <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden="true">
              <path d="M6 3l5 5-5 5" />
            </svg>
          </button>
        )}
        <b>{name}</b>
        <span className="folder-count">{words.pictures(folder)}</span>
      </div>
      <MarkChoice
        aria-label={words.holds(name)}
        kind={folder.kind}
        // The art root is other until it is marked, which is no folder's doing.
        follows={folder.mark === null && !isRoot}
        onPress={(kind) => onMark(folder.mark === kind && !isRoot ? null : kind)}
      />
    </li>
  );
}
