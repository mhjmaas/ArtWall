import { useId, type Ref } from "react";
import EditField from "@/components/EditField";
import { KINDS, type Kind } from "@/lib/completeArtwork";
import type { NewWork } from "./useNewWork";

const nameOf = (kind: Kind) =>
  KINDS.find(({ id }) => id === kind)?.name ?? kind;

/** What there is to say about the kind, and nothing when the folder says it all. */
function noteOn(work: NewWork, hasCurator: boolean): string | null {
  const { folder, ownKind, asksKind } = work;
  if (asksKind) {
    return "Nobody marked this folder yet, so say what this picture is.";
  }
  if (folder && folder.kind === null) {
    return "This is for this picture alone. The folder stays without a mark.";
  }
  const kind = ownKind ?? folder?.kind;
  return hasCurator && kind && kind !== "art"
    ? "It is not art, so the Curator leaves it alone."
    : null;
}

interface KindOfPictureProps {
  work: NewWork;
  /** The Curator has a model. */
  hasCurator: boolean;
  ref: Ref<HTMLSelectElement>;
}

/** What the picture is: as its folder, or what the user says about it alone. */
export default function KindOfPicture({
  work,
  hasCurator,
  ref,
}: KindOfPictureProps) {
  const noteId = useId();
  const { folder, ownKind, asksKind, missing, problem, saving } = work;
  const wrong =
    missing === "kind"
      ? "Choose what this picture is. Nobody marked its folder yet."
      : problem?.about === "kind"
        ? problem.message
        : undefined;
  const note = wrong ? null : noteOn(work, hasCurator);
  let unsaid = "As its folder";
  if (folder) {
    unsaid = folder.kind
      ? `${nameOf(folder.kind)}, as its folder`
      : "Choose one";
  }
  return (
    <EditField
      label="Kind"
      origin={ownKind && { name: "You" }}
      problem={wrong}
      noteId={note ? noteId : undefined}
      found={
        note && (
          <p id={noteId} className="adding-say">
            {note}
          </p>
        )
      }
    >
      {(control) => (
        <select
          {...control}
          ref={ref}
          className="edit-input select-field"
          value={ownKind ?? ""}
          aria-required={asksKind}
          disabled={saving}
          onChange={({ target }) =>
            work.chooseKind(
              KINDS.find(({ id }) => id === target.value)?.id ?? null,
            )
          }
        >
          <option value="">{unsaid}</option>
          {KINDS.map(({ id, name }) => (
            <option key={id} value={id}>
              {name}
            </option>
          ))}
        </select>
      )}
    </EditField>
  );
}
