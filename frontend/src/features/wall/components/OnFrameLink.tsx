import FrameScreen from "@/components/FrameScreen";
import type { Artwork } from "@/lib/api";
import { detailPath, followInPage } from "@/lib/navigation/routing";
import type { FilterState } from "@/lib/wallState";

/** On the ledge of wide screens: what the favorite Frame shows now, as the way to
 * that artwork. */
export default function OnFrameLink({
  name,
  artwork,
  filters,
  onOpen,
}: {
  /** What the user calls the Frame. */
  name: string;
  artwork: Artwork;
  filters: FilterState;
  onOpen: (artworkId: string) => void;
}) {
  const label = `On the ${name}: ${artwork.title}. Open it`;
  return (
    <a
      href={detailPath(artwork.id, filters)}
      className="on-frame-link"
      aria-label={label}
      title={label}
      onClick={followInPage(() => onOpen(artwork.id))}
    >
      <FrameScreen artwork={artwork} dot />
    </a>
  );
}
