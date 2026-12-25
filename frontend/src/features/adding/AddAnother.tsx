import type { Ref } from "react";
import { useFilePicker } from "./useFilePicker";

/** Choose the next picture, right after one was added. */
export default function AddAnother({
  onChoose,
  ref,
}: {
  onChoose: (file: File) => void;
  ref: Ref<HTMLButtonElement>;
}) {
  const picker = useFilePicker(onChoose);
  return (
    <>
      <button
        ref={ref}
        type="button"
        className="text-link self-start"
        onClick={picker.open}
      >
        Add another
      </button>
      {picker.input}
    </>
  );
}
