import { useRef, type ReactNode } from "react";

/** Exactly what scans find. With "image/*", an iPhone's files and Android hand over
 * HEIC, and with exact types Safari on a Mac converts it. */
const FORMATS =
  "image/bmp,image/gif,image/jpeg,image/png,image/tiff,image/webp";

/** What starting to add a picture leads to. */
export interface StartAdding {
  /** Take a file that was chosen. */
  choose: (file: File) => void;
  /** Open the page for adding when it has something to say or to ask before a file is
   * chosen, and tell whether it did. */
  opensPage?: () => boolean;
}

/** The device's own way to choose one picture, unless the page for adding opens instead.
 * The input has to be in the page. */
export function useFilePicker({ choose, opensPage }: StartAdding): {
  input: ReactNode;
  open: () => void;
} {
  const inputRef = useRef<HTMLInputElement>(null);
  return {
    input: (
      <input
        ref={inputRef}
        type="file"
        accept={FORMATS}
        hidden
        onChange={({ currentTarget }) => {
          const file = currentTarget.files?.[0];
          // So that choosing the same file again is a change too.
          currentTarget.value = "";
          if (file) {
            choose(file);
          }
        }}
      />
    ),
    open: () => {
      if (!opensPage?.()) {
        inputRef.current?.click();
      }
    },
  };
}
