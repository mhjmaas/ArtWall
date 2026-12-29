import { useId } from "react";
import { useMessages } from "@/hooks/useMessages";
import { messages } from "./messages";
import type { Cropping } from "./useCrop";

/** The choice between the whole picture and a crop. */
export default function KeepChoice({
  isOn,
  isPossible,
  turn,
}: Pick<Cropping, "isOn" | "isPossible" | "turn">) {
  const { choice } = useMessages(messages);
  const name = useId();
  return (
    <div
      className="segments crop-choice"
      role="radiogroup"
      aria-label={choice.label}
    >
      <label>
        <input
          type="radio"
          name={name}
          checked={!isOn}
          onChange={() => turn(false)}
        />
        {choice.whole}
      </label>
      <label>
        <input
          type="radio"
          name={name}
          checked={isOn}
          disabled={!isPossible}
          onChange={() => turn(true)}
        />
        {choice.crop}
      </label>
    </div>
  );
}
