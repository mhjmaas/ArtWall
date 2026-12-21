import FoldersPanel from "@/features/folders/FoldersPanel";
import { useFolders } from "@/features/folders/useFolders";
import ListsPanel from "@/features/lists/ListsPanel";
import { useSourcesInUse } from "@/features/lookup/useSourcesInUse";
import SetupPage from "@/features/setup/SetupPage";

interface SetupScreenProps {
  wallHref: string;
  sourcesHref: string;
  onOpenSources: () => void;
  onClose: () => void;
}

/** Artwall setup, with the panels of the features that have something to set up. */
export default function SetupScreen({
  wallHref,
  sourcesHref,
  onOpenSources,
  onClose,
}: SetupScreenProps) {
  const folders = useFolders();
  const sourcesInUse = useSourcesInUse();
  return (
    <SetupPage
      panels={[
        {
          id: "folders",
          name: "Folders",
          note: "What is art, and what is not",
          title: "What is in each folder",
          hint: "A folder follows the one around it until you mark it.",
          content: <FoldersPanel marks={folders} />,
        },
        {
          id: "lists",
          name: "Styles, tags and collections",
          note: "What the Curator sorts into",
          title: "What your art is sorted into",
          hint: "The Curator chooses only from these lists. A sentence about what belongs in each helps it choose well.",
          content: <ListsPanel />,
        },
      ]}
      links={[
        {
          name: "Metadata sources",
          note: sourcesInUse ?? "Where details are looked up",
          href: sourcesHref,
          onOpen: onOpenSources,
        },
      ]}
      back={{ label: "Back to the wall", href: wallHref }}
      onClose={onClose}
    />
  );
}
