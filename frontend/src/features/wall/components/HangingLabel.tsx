import { useMessages } from "@/hooks/useMessages";
import type { Artwork } from "@/lib/api";
import { sharedMessages } from "@/lib/language/messages";

/** A small label on the wall, for an artwork whose link already has its name. */
export default function HangingLabel({
  artwork: { title, artist },
}: {
  artwork: Pick<Artwork, "title" | "artist">;
}) {
  const { labels } = useMessages(sharedMessages);
  return (
    <p className="hanging-label label-card" aria-hidden="true">
      <b className="line-clamp-2">{title}</b>
      <span className="block truncate text-[0.9375rem] text-(--surface-soft)">
        {artist ?? labels.none.artist}
      </span>
    </p>
  );
}
