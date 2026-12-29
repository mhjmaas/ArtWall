import type { Step } from "@/lib/curatorStep";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { inPlainWords } from "@/lib/told";
import CheckMark from "./CheckMark";

/** A step that the Curator took, in a list of steps: checked, or with a dash when it
 * did not work. An item can glide as more steps come. */
export default function TakenStep({
  step,
  item,
}: {
  step: Step;
  item?: number;
}) {
  const shared = useMessages(sharedMessages);
  return (
    <li data-failed={step.failed || undefined} data-item={item}>
      {step.failed ? (
        <span className="check-box dash-box" aria-hidden="true" />
      ) : (
        <CheckMark checked />
      )}
      {inPlainWords(step.told, shared)}
    </li>
  );
}
