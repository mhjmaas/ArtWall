import { useState } from "react";
import type { FolderToChoose } from "@/features/adding/savingApi";
import { useNewFolder, type NewFolder } from "./useNewFolder";

export interface PickingFolder {
  /** The list is open, in the place of the form. */
  isOpen: boolean;
  /** The one that is chosen in the list, which is used only once that is confirmed. */
  chosen: FolderToChoose | null;
  choose: (folder: FolderToChoose) => void;
  /** Naming a new one in the chosen one, or in the art root without one. */
  naming: NewFolder;
  canUse: boolean;
  /** Use what is chosen, or named. */
  use: () => void;
  open: (folder: FolderToChoose | null) => void;
  close: () => void;
}

/** Choosing a folder in the list, or naming a new one there. */
export function usePickingFolder(
  onUse: (folder: FolderToChoose) => void,
  /** Does the change between the form and the list, maybe a moment later. */
  move: (change: () => void) => void,
): PickingFolder {
  const [picking, setPicking] = useState<{
    chosen: FolderToChoose | null;
  } | null>(null);
  const chosen = picking?.chosen ?? null;
  const naming = useNewFolder(chosen?.path ?? "");
  const isNaming = naming.name !== null;
  const canUse = isNaming ? naming.isUsable : chosen !== null;
  const leave = () => {
    setPicking(null);
    naming.stop();
  };
  const use = async () => {
    const folder = isNaming ? await naming.take() : chosen;
    if (folder) {
      move(() => {
        onUse(folder);
        leave();
      });
    }
  };
  return {
    isOpen: picking !== null,
    chosen,
    choose: (folder) => setPicking({ chosen: folder }),
    naming,
    canUse,
    use: () => {
      if (canUse) {
        void use();
      }
    },
    // A new one is not in the list.
    open: (folder) =>
      move(() => setPicking({ chosen: folder?.isNew ? null : folder })),
    close: () => move(leave),
  };
}
