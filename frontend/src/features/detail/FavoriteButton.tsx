import { HeartIcon } from "@/components/icons";
import { useMessages } from "@/hooks/useMessages";
import { messages } from "./messages";
import type { Favorite } from "./useFavorite";

interface FavoriteButtonProps {
  favorite: Favorite;
  className?: string;
  /** Show the heart alone, where the ledge has little room. */
  compact?: boolean;
}

export default function FavoriteButton({
  favorite: { isFavorite, pending, toggle },
  className = "",
  compact = false,
}: FavoriteButtonProps) {
  const words = useMessages(messages).favorite;
  // Not disabled while it saves, because that would drop the keyboard focus.
  return (
    <button
      type="button"
      className={`button ${className}`}
      aria-pressed={isFavorite}
      aria-busy={pending}
      onClick={toggle}
    >
      <HeartIcon filled={isFavorite} />
      <span className={compact ? "sr-only" : ""}>
        {isFavorite ? words.added : words.add}
      </span>
    </button>
  );
}
