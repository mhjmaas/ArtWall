import { useId, type Ref } from "react";
import MarkChoice from "@/components/MarkChoice";
import { useMessages } from "@/hooks/useMessages";
import { folderName, parentOf } from "@/lib/folderPaths";
import { codeWords } from "@/lib/language/codes/list";
import { sharedMessages, type SharedMessages } from "@/lib/language/messages";
import type { NewWork } from "@/features/adding/useNewWork";
import { messages, type FolderWords } from "./messages";

/** Say where the answer comes from, or that there is none. */
function wordsAbout(
  { folder, holds, missing }: NewWork,
  words: FolderWords["holds"],
  { codes }: SharedMessages,
): string {
  if (missing === "holds") {
    return codeWords({ code: "holds-missing", values: {} }, codes);
  }
  if (holds) {
    return words.said;
  }
  if (folder?.mark) {
    return words.marked;
  }
  return folder?.kind
    ? words.asAround(folderName(parentOf(folder.path)))
    : words.later;
}

interface FolderHoldsProps {
  work: NewWork;
  saving: boolean;
  ref: Ref<HTMLDivElement>;
}

/** What a new or empty folder holds, which marks it. No other work changes with that. */
export default function FolderHolds({ work, saving, ref }: FolderHoldsProps) {
  const shared = useMessages(sharedMessages);
  const { holds } = useMessages(messages);
  const id = useId();
  const wrong = work.missing === "holds";
  return (
    <div className="folder-holds">
      <h3 id={`${id}-question`}>{holds.question}</h3>
      <MarkChoice
        ref={ref}
        aria-labelledby={`${id}-question`}
        aria-describedby={`${id}-words`}
        kind={work.heldKind}
        follows={work.holds === null && work.folder?.mark === null}
        wrong={wrong}
        unavailable={saving}
        onPress={work.sayHolds}
      />
      <p
        id={`${id}-words`}
        className="adding-say"
        data-wrong={wrong || undefined}
        role={wrong ? "alert" : undefined}
      >
        {wordsAbout(work, holds, shared)}
      </p>
    </div>
  );
}
