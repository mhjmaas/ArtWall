import { useId, type Ref } from "react";
import MarkChoice from "@/components/MarkChoice";
import { folderName, parentOf } from "@/lib/wallSections";
import type { NewWork } from "@/features/adding/useNewWork";

/** Say where the answer comes from, or that there is none. */
function wordsAbout({ folder, holds, missing }: NewWork): string {
  if (missing === "holds") {
    return "Choose what this folder holds.";
  }
  if (holds) {
    return "This marks the folder, as in Settings.";
  }
  if (folder?.mark) {
    return "It was marked before, and still is.";
  }
  if (folder?.kind) {
    const around = folderName(parentOf(folder.path));
    return `As ${around ? `“${around}”` : "the art folder"}, the folder around it.`;
  }
  return "This counts for everything that you put in it later, too.";
}

interface FolderHoldsProps {
  work: NewWork;
  saving: boolean;
  ref: Ref<HTMLDivElement>;
}

/** What a new or empty folder holds, which marks it. No other work changes with that. */
export default function FolderHolds({ work, saving, ref }: FolderHoldsProps) {
  const id = useId();
  const wrong = work.missing === "holds";
  return (
    <div className="folder-holds">
      <h3 id={`${id}-question`}>What does this folder hold?</h3>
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
        {wordsAbout(work)}
      </p>
    </div>
  );
}
