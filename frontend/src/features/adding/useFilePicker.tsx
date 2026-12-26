import { useRef, type ReactNode } from "react";

/** Exactly what scans find. With "image/*", an iPhone's files and Android hand over
 * HEIC, and with exact types Safari on a Mac converts it. */
const FORMATS =
  "image/bmp,image/gif,image/jpeg,image/png,image/tiff,image/webp";

/** What starting to add a picture leads to. */
export interface StartAdding {
  choose: (file: File) => void;
  /** Go on with a picture from before, and tell whether there may be one. */
  goOn?: () => boolean;
}

/** The device's own way to choose one picture, unless there may be one to go on with. The
 * input has to be in the page. */
export function useFilePicker({ choose, goOn }: StartAdding): {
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
      if (!goOn?.()) {
        inputRef.current?.click();
      }
    },
  };
}
