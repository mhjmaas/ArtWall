import { KINDS, type Kind } from "@/lib/completeArtwork";
import type { FolderKind } from "@/features/edit/folderKind";
import EditField, { type ShownOrigin } from "@/components/EditField";
import type { ReactNode } from "react";

interface KindFieldProps {
  folderKind: FolderKind;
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

/** Chooses what the picture is, or lets it follow its folder. */
export default function KindField({
  folderKind,
  value,
  about,
  saving,
  onChange,
}: KindFieldProps) {
  const isOwn = value !== "" && !folderKind.decides;
  return (
    <EditField label="Kind" {...about} origin={isOwn ? about.origin : null}>
      {(control) =>
        folderKind.decides ? (
          <output {...control} className="edit-input">
            {folderKind.text}
          </output>
        ) : (
          <select
            {...control}
            className="edit-input select-field"
            value={value}
            aria-disabled={saving}
            onChange={({ target }) =>
              onChange(KINDS.find(({ id }) => id === target.value)?.id ?? "")
            }
          >
            <option value="">{folderKind.text}</option>
            {KINDS.map((kind) => (
              <option key={kind.id} value={kind.id}>
                {kind.name}
              </option>
            ))}
          </select>
        )
      }
    </EditField>
  );
}
