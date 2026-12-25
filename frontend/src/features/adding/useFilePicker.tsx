import { useRef, type ReactNode } from "react";

/** Exactly what scans find. With "image/*", an iPhone's files and Android hand over
 * HEIC, and with exact types Safari on a Mac converts it. */
const FORMATS =
  "image/bmp,image/gif,image/jpeg,image/png,image/tiff,image/webp";

/** The device's own way to choose one picture. The input has to be in the page. */
export function useFilePicker(onChoose: (file: File) => void): {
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
            onChoose(file);
          }
        }}
      />
    ),
    open: () => inputRef.current?.click(),
  };
}
