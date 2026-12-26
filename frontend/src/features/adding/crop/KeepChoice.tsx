import { useId } from "react";
import type { Cropping } from "./useCrop";

/** The choice between the whole picture and a crop. */
export default function KeepChoice({
  isOn,
  isPossible,
  turn,
}: Pick<Cropping, "isOn" | "isPossible" | "turn">) {
  const name = useId();
  return (
    <div
      className="segments crop-choice"
      role="radiogroup"
      aria-label="What Artwall keeps"
    >
      <label>
        <input
          type="radio"
          name={name}
          checked={!isOn}
          onChange={() => turn(false)}
        />
        Whole picture
      </label>
      <label>
        <input
          type="radio"
          name={name}
          checked={isOn}
          disabled={!isPossible}
          onChange={() => turn(true)}
        />
        Crop to 16:9
      </label>
    </div>
  );
}
