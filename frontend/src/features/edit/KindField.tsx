import { KINDS, type CompleteArtwork, type Kind } from "@/lib/completeArtwork";
import EditField, { type ShownOrigin } from "@/components/EditField";
import type { ReactNode } from "react";

interface KindFieldProps {
  original: CompleteArtwork;
  /** Empty: as its folder. */
  value: Kind | "";
  about: {
    origin: ShownOrigin | null;
    problem: string | undefined;
    found: ReactNode;
  };
  saving: boolean;
  onChange: (kind: Kind | "") => void;
}

function kindName(kind: Kind): string {
  return KINDS.find(({ id }) => id === kind)?.name ?? kind;
}

function folderKind(artwork: CompleteArtwork): string {
  return `${kindName(artwork.folder_kind)}, as its folder`;
}

/** Say which kind is stored, as the field shows it. */
export function storedKind(artwork: CompleteArtwork): string {
  return artwork.origins.kind ? kindName(artwork.kind) : folderKind(artwork);
}

/** Chooses what the artwork is, or lets it follow its folder. */
export default function KindField({
  original,
  value,
  about,
  saving,
  onChange,
}: KindFieldProps) {
  return (
    <EditField label="Kind" {...about} origin={value ? about.origin : null}>
      {(control) => (
        <select
          {...control}
          className="edit-input select-field"
          value={value}
          aria-disabled={saving}
          onChange={({ target }) =>
            onChange(KINDS.find(({ id }) => id === target.value)?.id ?? "")
          }
        >
          <option value="">{folderKind(original)}</option>
          {KINDS.map((kind) => (
            <option key={kind.id} value={kind.id}>
              {kind.name}
            </option>
          ))}
        </select>
      )}
    </EditField>
  );
}
