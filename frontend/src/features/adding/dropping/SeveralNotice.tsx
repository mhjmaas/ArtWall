import { PassingNotice } from "@/components/WallMessage";
import { messages } from "@/features/adding/language/messages";
import { useMessages } from "@/hooks/useMessages";
import type { FileDrop } from "./useFileDrop";

/** Tells by the ledge why several files at once add nothing. */
export default function SeveralNotice({ several, forgetSeveral }: FileDrop) {
  const { dropping } = useMessages(messages);
  return (
    several > 0 && (
      <PassingNotice
        // It is told again each time.
        key={several}
        text={dropping.several}
        onPassed={forgetSeveral}
      />
    )
  );
}
