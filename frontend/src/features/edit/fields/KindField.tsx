import type { ReactNode, Ref } from "react";
import EditField, { type ShownOrigin } from "@/components/EditField";
import MarkChoice from "@/components/MarkChoice";
import type { FolderKind } from "@/features/edit/folderKind";
import type { Kind, KindTold } from "@/lib/completeArtwork";

interface KindFieldProps {
  folderKind: FolderKind;
  /** Empty: as its folder. */
  value: Kind | "";
  about: {
    origin: ShownOrigin | null;
    problem: string | undefined;
    found: ReactNode;
  };
  told?: KindTold;
  /** Of the words about it, which stand somewhere else. */
  toldId?: string;
  saving: boolean;
  ref?: Ref<HTMLDivElement>;
  onChange: (kind: Kind | "") => void;
}

/** Chooses what the picture is, or lets it follow its folder. */
export default function KindField({
  folderKind,
  value,
  about,
  told,
  toldId,
  saving,
  ref,
  onChange,
}: KindFieldProps) {
  const follows = value === "";
  const itsFolder = folderKind.kind && { name: folderKind.from };
  return (
    <EditField
      label="Kind"
      {...about}
      origin={follows ? itsFolder : about.origin}
      noteId={told?.words ? toldId : undefined}
      invalid={told?.wrong}
    >
      {(control) => (
        <MarkChoice
          ref={ref}
          of="picture"
          aria-labelledby={`${control.id}-label`}
          aria-describedby={control["aria-describedby"]}
          kind={follows ? folderKind.kind : value}
          follows={follows}
          wrong={control["aria-invalid"]}
          unavailable={saving}
          // Pressing it again has it follow the folder, as a folder follows another.
          onPress={(kind) => onChange(kind === value ? "" : kind)}
        />
      )}
    </EditField>
  );
}
