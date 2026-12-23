import { useRef } from "react";
import { moveForEditing } from "./editMove";

interface EditMoveOptions {
  artworkId: string;
  editing: boolean;
  /** Another page is open over this one, so nobody would see it move. */
  covered: boolean;
  onEditingChange: (open: boolean) => void;
}

/** Open and close the form, with the artworks moving out of its way and back. */
export function useEditMove({
  artworkId,
  editing,
  covered,
  onEditingChange,
}: EditMoveOptions): (open: boolean) => void {
  const shownIdRef = useRef(artworkId);
  shownIdRef.current = artworkId;
  return (open) => {
    if (open === editing || covered) {
      onEditingChange(open);
      return;
    }
    moveForEditing(open, () => {
      // The change waits a frame, and a step to another artwork may come first.
      // The form must not open there with the details of this one.
      if (!open || shownIdRef.current === artworkId) {
        onEditingChange(open);
      }
    });
  };
}
