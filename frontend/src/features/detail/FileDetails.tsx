import type { ReactNode } from "react";
import type { Artwork } from "@/lib/api";
import { displayedSize } from "@/lib/artworkShape";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { messages, type DetailWords } from "./messages";
import type { CompleteArtwork, Place } from "@/lib/completeArtwork";

type FileWords = DetailWords["file"];

function dimensionsLabel(artwork: Artwork, words: FileWords): string {
  const size = displayedSize(artwork);
  if (size === null) {
    return words.unknown;
  }
  const { width, height } = size;
  if (width === height) {
    return words.size(width, height, "square");
  }
  return words.size(width, height, width > height ? "landscape" : "portrait");
}

/** Every place where the same file is, also where one is missing. */
function PlaceList({ places }: { places: Place[] }) {
  const words = useMessages(messages).file;
  return (
    <ul className="m-0 grid list-none gap-1.5 p-0">
      {places.map(({ relative_path: path, missing }) => (
        <li key={path}>{missing ? words.missing(path) : path}</li>
      ))}
    </ul>
  );
}

/** The facts about an artwork's file, as opposed to the art. */
export default function FileDetails({
  artwork,
}: {
  artwork: Artwork | CompleteArtwork;
}) {
  const words = useMessages(messages).file;
  const { artRoot } = useMessages(sharedMessages).labels;
  // The places of copies are not on the wall, and arrive a little later.
  const places = "places" in artwork ? artwork.places : [];
  const where: [string, ReactNode][] =
    places.length > 1
      ? [[words.places, <PlaceList key="places" places={places} />]]
      : [
          [words.file, artwork.filename],
          [words.folder, artwork.folder || artRoot],
        ];
  const rows: [string, ReactNode][] = [
    ...where,
    [words.dimensions, dimensionsLabel(artwork, words)],
    [words.format, words.formatAndSize(artwork.format, artwork.file_size)],
    [words.modified, words.modifiedAt(artwork.modified_at)],
  ];

  return (
    <dl className="mb-2.5 mt-0 grid grid-cols-[92px_minmax(0,1fr)] gap-x-3 gap-y-1.5 text-[0.9375rem] leading-[1.35]">
      {rows.map(([term, value]) => (
        <div key={term} className="contents">
          <dt className="text-(--surface-soft)">{term}</dt>
          <dd className="m-0 [overflow-wrap:anywhere]">{value}</dd>
        </div>
      ))}
    </dl>
  );
}
