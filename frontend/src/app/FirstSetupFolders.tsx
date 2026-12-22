import FileNamesRow from "@/features/file-names/FileNamesRow";
import FoldersPanel from "@/features/folders/FoldersPanel";
import { useFolders } from "@/features/folders/useFolders";
import StepPanel from "@/features/first-setup/StepPanel";

/** The folders to mark in the first step, loaded once the first scan is done. */
export default function FirstSetupFolders() {
  const folders = useFolders();
  return (
    <StepPanel
      title="What is in each folder"
      hint="A folder follows the one around it until you mark it."
    >
      <FoldersPanel marks={folders} />
      <FileNamesRow />
    </StepPanel>
  );
}
