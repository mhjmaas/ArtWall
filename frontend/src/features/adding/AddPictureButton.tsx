import IconButton from "@/components/IconButton";
import { useFilePicker } from "./useFilePicker";

/** Choose a picture to add, as an icon on the ledge. Phones have no room for it. */
export default function AddPictureButton({
  onChoose,
}: {
  onChoose: (file: File) => void;
}) {
  const picker = useFilePicker(onChoose);
  return (
    <div className="contents max-sm:hidden">
      <IconButton name="Add a picture" onPress={picker.open} size={22}>
        <path d="M11 3v16M3 11h16" />
      </IconButton>
      {picker.input}
    </div>
  );
}
