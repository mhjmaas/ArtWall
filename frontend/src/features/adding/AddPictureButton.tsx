import IconButton from "@/components/IconButton";
import { useFilePicker, type StartAdding } from "./useFilePicker";

/** Choose a picture to add, as an icon on the ledge. Phones have no room for it. */
export default function AddPictureButton({
  start,
}: {
  start: StartAdding;
}) {
  const picker = useFilePicker(start);
  return (
    <div className="contents max-sm:hidden">
      <IconButton name="Add a picture" onPress={picker.open} size={22}>
        <path d="M11 3v16M3 11h16" />
      </IconButton>
      {picker.input}
    </div>
  );
}
