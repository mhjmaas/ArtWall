import { useCallback, useEffect, useRef, useState } from "react";
import { carriesFiles } from "@/lib/droppedFiles";

/** The pointer left the window, unless something is entered right after. Safari does
 * not tell what the pointer went on to, so each thing on the way looks the same. */
const LEFT_MS = 100;
/** Browsers tell at least three times a second that something is still dragged over the
 * page, also while it is held still. */
const LOST_MS = 2000;

export interface FileDrop {
  /** A file is over the page now. */
  over: boolean;
  /** Counts how often several files were dropped at once since the last one alone. */
  several: number;
  forgetSeveral: () => void;
}

/** A picture that is dragged from a page, this one too, comes with its HTML. */
const isFile = (event: DragEvent) =>
  carriesFiles(event) && !event.dataTransfer?.types.includes("text/html");

/** What was really dropped: one file, several things, or nothing to add. */
function dropped(transfer: DataTransfer | null): File | "several" | null {
  const items = [...(transfer?.items ?? [])].filter(
    ({ kind }) => kind === "file",
  );
  const isFolder = (item: DataTransferItem) =>
    item.webkitGetAsEntry()?.isDirectory ?? false;
  if (items.every(isFolder)) {
    return null;
  }
  return items.length > 1 ? "several" : items[0].getAsFile();
}

/** Take one file that is dropped anywhere on the page, or none while there is nothing to
 * take it. A question that is open has to be answered first. */
export function useFileDrop(take: ((file: File) => void) | null): FileDrop {
  const [over, setOver] = useState(false);
  const [several, setSeveral] = useState(0);
  const takeRef = useRef(take);
  takeRef.current = take;

  useEffect(() => {
    let timer = 0;
    const goAfter = (wait: number) => {
      window.clearTimeout(timer);
      timer = window.setTimeout(() => setOver(false), wait);
    };
    const goNow = () => {
      window.clearTimeout(timer);
      setOver(false);
    };
    const isTaken = (event: DragEvent) =>
      takeRef.current !== null &&
      isFile(event) &&
      !document.querySelector("dialog[open]");

    const follow = (event: DragEvent) => {
      if (isTaken(event) && event.dataTransfer) {
        event.preventDefault();
        event.dataTransfer.dropEffect = "copy";
        setOver(true);
        goAfter(LOST_MS);
      }
    };
    const leave = (event: DragEvent) => {
      if (event.relatedTarget === null) {
        goAfter(LEFT_MS);
      }
    };
    const drop = (event: DragEvent) => {
      goNow();
      if (!isTaken(event)) {
        return;
      }
      event.preventDefault();
      const what = dropped(event.dataTransfer);
      if (what === "several") {
        setSeveral((times) => times + 1);
      } else if (what) {
        setSeveral(0);
        takeRef.current?.(what);
      }
    };
    const press = ({ key }: KeyboardEvent) => {
      if (key === "Escape") {
        goNow();
      }
    };

    window.addEventListener("dragenter", follow);
    window.addEventListener("dragover", follow);
    window.addEventListener("dragleave", leave);
    window.addEventListener("drop", drop);
    window.addEventListener("keydown", press, { capture: true });
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("dragenter", follow);
      window.removeEventListener("dragover", follow);
      window.removeEventListener("dragleave", leave);
      window.removeEventListener("drop", drop);
      window.removeEventListener("keydown", press, { capture: true });
    };
  }, []);

  return {
    over: over && take !== null,
    several,
    // The same one each time, or the notice would start waiting anew.
    forgetSeveral: useCallback(() => setSeveral(0), []),
  };
}
