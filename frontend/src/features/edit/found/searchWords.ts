import { listedName } from "@/features/edit/editRules";
import { languageOf } from "@/features/edit/textLanguages";
import type { DetailsForm } from "@/features/edit/useDetailsForm";
import type { Artwork } from "@/lib/api";
import type { CompleteArtwork } from "@/lib/completeArtwork";
import { NOT_KNOWN } from "@/lib/language/language";
import { wordFinder } from "@/lib/searchText";
import type { TextsByLanguage } from "@/lib/textsByLanguage";
import type { FilledWords } from "@/lib/wordsToSearch";

/** Put a title and an artist together. File names often hold the artist already. */
function joined(title: string, artist: string): string {
  const complete = wordFinder(artist)(title) ? title : `${title} ${artist}`;
  return complete.trim();
}

function filled(
  words: string,
  titles: TextsByLanguage,
  own: string | null,
  artistIn: (language: string) => string,
): FilledWords {
  const languages = Object.keys(titles)
    .filter((language) => language !== NOT_KNOWN)
    .sort((one, other) => Number(other === own) - Number(one === own));
  return {
    words,
    inLanguages: languages.map((language) => ({
      language,
      words: joined(titles[language], artistIn(language)),
    })),
  };
}

/** The words to start a search with. A title that the user typed has no others: those that
 * the work has can be of what it was taken for before. */
export function searchWords(
  form: Pick<
    DetailsForm,
    "draft" | "fills" | "start" | "review" | "language" | "known"
  >,
): FilledWords {
  const { draft, fills, start, review, known } = form;
  const { title, artist } = fills.fields;
  const typed = review.changed.has("title");
  const titles = typed ? {} : start.texts.title.by_language;
  const called = listedName(draft.artist, known.artists);
  const names =
    artist?.texts ?? known.artists.alsoCalled.get(called ?? draft.artist);
  return filled(
    joined(draft.title, draft.artist),
    title?.texts ?? titles,
    languageOf(form, "title"),
    (language) => names?.[language] ?? draft.artist,
  );
}

/** The title of a work alone. */
export function titleWords(artwork: Artwork | CompleteArtwork): FilledWords {
  const own = artwork.title_language;
  const titles = "texts" in artwork ? artwork.texts.title.by_language : {};
  return filled(artwork.title, titles, own, () => "");
}
