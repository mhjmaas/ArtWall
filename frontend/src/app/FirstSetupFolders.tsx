import { messages as addingMessages } from "@/features/adding/language/messages";
import FileNamesRow from "@/features/file-names/FileNamesRow";
import FoldersPanel from "@/features/folders/FoldersPanel";
import { messages } from "@/features/folders/messages";
import { useFolders } from "@/features/folders/useFolders";
import StepPanel from "@/features/first-setup/StepPanel";
import { useMessages } from "@/hooks/useMessages";

interface FirstSetupFoldersProps {
  /** The catalog's snapshot, which changes while art is copied. */
  snapshot: number | null;
  /** Add another picture. Null when the art was copied. */
  onAddAnother: (() => void) | null;
}

/** The folders to mark in the first step, loaded once the first scan is done. */
export default function FirstSetupFolders({
  snapshot,
  onAddAnother,
}: FirstSetupFoldersProps) {
  const { addAnother } = useMessages(addingMessages);
  const { part } = useMessages(messages);
  const folders = useFolders(snapshot);
  return (
    <StepPanel title={part.title} hint={part.hint}>
      <FoldersPanel marks={folders} />
      {onAddAnother && (
        <button
          type="button"
          className="text-link mt-2"
          onClick={onAddAnother}
        >
          {addAnother}
        </button>
      )}
      <FileNamesRow />
    </StepPanel>
  );
}
