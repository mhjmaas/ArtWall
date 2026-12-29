import { useLayoutEffect, useRef } from "react";
import type { NewWork } from "./useNewWork";

/** Take the user to what holds up saving, each time that something does. Returns the
 * places for what it can be. */
export function useFocusOnWrong(
  { missing, problem, stops }: NewWork,
  /** The picture itself did not arrive. */
  isNotSent: boolean,
) {
  const folderRef = useRef<HTMLButtonElement>(null);
  const holdsRef = useRef<HTMLDivElement>(null);
  const kindRef = useRef<HTMLDivElement>(null);
  const fileRef = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    if (stops === 0) {
      return;
    }
    let wrong: HTMLElement | null = null;
    if (missing === "holds") {
      wrong = holdsRef.current?.querySelector("button") ?? null;
    } else if (missing === "kind" || problem?.about === "kind") {
      wrong = kindRef.current?.querySelector("button") ?? null;
    } else if (missing === "folder" || problem?.about === "folder") {
      wrong = folderRef.current;
    } else if (problem || isNotSent) {
      wrong = fileRef.current;
    }
    wrong?.focus();
    // With the words under it.
    const about =
      wrong === fileRef.current
        ? wrong
        : (wrong?.closest(".edit-kind, .folder-holds") ?? wrong?.parentElement);
    about?.scrollIntoView({ block: "nearest" });
  }, [stops]);
  return { folderRef, holdsRef, kindRef, fileRef };
}
