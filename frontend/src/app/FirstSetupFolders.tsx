import FileNamesRow from "@/features/file-names/FileNamesRow";
import FoldersPanel from "@/features/folders/FoldersPanel";
import { useFolders } from "@/features/folders/useFolders";
import StepPanel from "@/features/first-setup/StepPanel";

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
  const folders = useFolders(snapshot);
  return (
    <StepPanel
      title="What is in each folder"
      hint="A folder follows the one around it until you mark it."
    >
      <FoldersPanel marks={folders} />
      {onAddAnother && (
        <button
          type="button"
          className="text-link mt-2"
          onClick={onAddAnother}
        >
          Add another picture
        </button>
      )}
      <FileNamesRow />
    </StepPanel>
  );
}
