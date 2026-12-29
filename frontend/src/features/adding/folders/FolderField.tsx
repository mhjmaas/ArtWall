import { useId, type Ref } from "react";
import type { NewWork } from "@/features/adding/useNewWork";
import Wrong from "@/features/adding/Wrong";
import { messages as addingMessages } from "@/features/adding/language/messages";
import { savingProblemWords } from "@/features/adding/savingProblems";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import FolderHolds from "./FolderHolds";
import { folderLabel } from "./folderTree";
import { messages } from "./messages";

interface FolderFieldProps {
  work: NewWork;
  saving: boolean;
  /** What is wrong comes from something that the user pressed. */
  afterPress: boolean;
  buttonRef: Ref<HTMLButtonElement>;
  holdsRef: Ref<HTMLDivElement>;
  /** Open the list of folders, which takes the place of the form. */
  onPick: () => void;
}

/** The folder that the picture goes in, and what that holds when nobody can tell yet. */
export default function FolderField({
  work,
  saving,
  afterPress,
  buttonRef,
  holdsRef,
  onPick,
}: FolderFieldProps) {
  const shared = useMessages(sharedMessages);
  const adding = useMessages(addingMessages);
  const words = useMessages(messages);
  const id = useId();
  const { folder, problem, missing, asksHolds } = work;
  const loading = work.list.folders === null && work.list.error === null;
  const wrong =
    missing === "folder"
      ? words.chooseFirst
      : problem?.about === "folder"
        ? savingProblemWords(problem, adding, shared)
        : null;
  return (
    <div className="edit-field folder-field">
      <div className="edit-field-head">
        <label id={`${id}-folder`} htmlFor={id}>
          {words.field}
        </label>
      </div>
      <button
        ref={buttonRef}
        id={id}
        type="button"
        className="edit-input folder-button"
        data-none={folder === null || undefined}
        data-wrong={wrong !== null || undefined}
        aria-labelledby={`${id}-folder ${id}-path`}
        aria-describedby={wrong ? `${id}-wrong` : undefined}
        aria-disabled={saving}
        onClick={() => {
          if (!saving) {
            onPick();
          }
        }}
      >
        <span id={`${id}-path`}>
          {folder
            ? folderLabel(folder.path, words)
            : loading
              ? words.loading
              : words.choose}
        </span>
        <svg width="10" height="6" viewBox="0 0 10 6" aria-hidden="true">
          <path d="M0 0h10L5 6z" fill="currentColor" />
        </svg>
      </button>
      {wrong && (
        <Wrong key={wrong} id={`${id}-wrong`} afterPress={afterPress}>
          {wrong}
        </Wrong>
      )}
      {!wrong && asksHolds && (
        <p className="adding-say">
          {folder?.isNew ? words.isNew : words.isEmpty}
        </p>
      )}
      {asksHolds && <FolderHolds work={work} saving={saving} ref={holdsRef} />}
    </div>
  );
}
