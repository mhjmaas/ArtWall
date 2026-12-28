import { useId, useLayoutEffect, useRef } from "react";
import { PlusIcon } from "@/components/icons";
import { useMessages } from "@/hooks/useMessages";
import { folderName } from "@/lib/folderPaths";
import { messages } from "./messages";
import type { NewFolder } from "./useNewFolder";

interface NewFolderEntryProps {
  /** The folder that it goes in. */
  parent: string;
  naming: NewFolder;
  /** Use the name as it is typed. */
  onUse: () => void;
  /** How far the names of the folders in there start from the edge, in pixels. */
  indent: number;
  /** Of an on-screen keyboard, or undefined without one. */
  keyboardHeight: string | undefined;
}

/** "New folder" in the list of folders, and the field for its name. */
export default function NewFolderEntry({
  parent,
  naming,
  onUse,
  indent,
  keyboardHeight,
}: NewFolderEntryProps) {
  const words = useMessages(messages).new;
  const id = useId();
  const partRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const startRef = useRef<HTMLButtonElement>(null);
  const isOpen = naming.name !== null;
  const wasOpenRef = useRef(isOpen);

  useLayoutEffect(() => {
    if (isOpen !== wasOpenRef.current) {
      wasOpenRef.current = isOpen;
      (isOpen ? inputRef : startRef).current?.focus({ preventScroll: true });
      partRef.current?.scrollIntoView({ block: "nearest" });
    }
  }, [isOpen]);
  useLayoutEffect(() => {
    // The keyboard only comes once the field has the focus, and the words can grow.
    if (isOpen) {
      partRef.current?.scrollIntoView({ block: "nearest" });
    }
  }, [keyboardHeight, naming.words]);

  return (
    <div
      ref={partRef}
      className="new-folder"
      style={{ paddingInlineStart: `${indent}px` }}
    >
      {naming.name === null ? (
        <button
          ref={startRef}
          type="button"
          className="new-folder-start"
          aria-label={words.startIn(folderName(parent))}
          onClick={naming.start}
        >
          <PlusIcon />
          <span>{words.start}</span>
        </button>
      ) : (
        <>
          <div
            className="new-folder-name"
            onKeyDown={(event) => {
              if (event.key === "Escape") {
                // Only the field goes, and not the list. An input method that is open
                // goes first.
                event.stopPropagation();
                if (!event.nativeEvent.isComposing) {
                  event.preventDefault();
                  naming.stop();
                }
              }
            }}
          >
            <input
              ref={inputRef}
              className="edit-input"
              aria-label={words.name}
              aria-describedby={`${id}-words`}
              aria-invalid={naming.wrong}
              placeholder={words.name}
              autoComplete="off"
              autoCapitalize="words"
              enterKeyHint="done"
              value={naming.name}
              onChange={({ target }) => naming.type(target.value)}
              onKeyDown={(event) => {
                // While an input method is open, this key is for that.
                if (event.key === "Enter" && !event.nativeEvent.isComposing) {
                  event.preventDefault();
                  onUse();
                }
              }}
            />
            <button
              type="button"
              className="button button-icon"
              aria-label={words.stop}
              title={words.stop}
              onClick={naming.stop}
            >
              <svg
                viewBox="0 0 10 10"
                className="size-3.5"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.6"
                aria-hidden="true"
              >
                <path d="M1 1l8 8M9 1l-8 8" />
              </svg>
            </button>
          </div>
          <p
            id={`${id}-words`}
            role="status"
            className="adding-say"
            data-wrong={naming.wrong || undefined}
          >
            {naming.words}
          </p>
        </>
      )}
    </div>
  );
}
