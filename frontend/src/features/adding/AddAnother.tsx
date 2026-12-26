import type { Ref } from "react";
import { useFilePicker, type StartAdding } from "./useFilePicker";

/** Choose the next picture, right after one was added. */
export default function AddAnother({
  start,
  ref,
}: {
  start: StartAdding;
  ref: Ref<HTMLButtonElement>;
}) {
  const picker = useFilePicker(start);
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
