import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { reasonOf } from "@/lib/requestErrors";
import { messages } from "./messages";
import type { Favorite } from "./useFavorite";

/** Tells that an artwork could not become a Favorite, or stay one. */
export default function FavoriteProblem({
  favorite: { error },
}: {
  favorite: Favorite;
}) {
  const { notUpdated } = useMessages(messages).favorite;
  const sharedWords = useMessages(sharedMessages);
  return (
    error && (
      <p role="alert" className="detail-notice label-card">
        {notUpdated(reasonOf(error, sharedWords))}
      </p>
    )
  );
}
