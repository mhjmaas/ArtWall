import IconButton from "@/components/IconButton";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";

/** Add a picture, as an icon on the ledge. */
export default function AddPictureButton({ onPress }: { onPress: () => void }) {
  const { addPicture } = useMessages(sharedMessages).wall;
  return (
    <IconButton name={addPicture} onPress={onPress} size={22}>
      <path d="M11 3v16M3 11h16" />
    </IconButton>
  );
}
