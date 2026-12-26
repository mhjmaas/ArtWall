import IconButton from "@/components/IconButton";

/** Add a picture, as an icon on the ledge. */
export default function AddPictureButton({ onPress }: { onPress: () => void }) {
  return (
    <IconButton name="Add a picture" onPress={onPress} size={22}>
      <path d="M11 3v16M3 11h16" />
    </IconButton>
  );
}
