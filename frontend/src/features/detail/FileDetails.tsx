import { useEffect, useRef, type ReactNode } from "react";
import type { Artwork } from "@/lib/api";
import { displayedSize } from "@/lib/artworkShape";
import type { CompleteArtwork, Place } from "@/lib/completeArtwork";

function dimensionsLabel(artwork: Artwork): string {
  const size = displayedSize(artwork);
  if (size === null) {
    return "Unknown";
  }
  const { width, height } = size;
  let orientation = "square";
  if (width !== height) {
    orientation = width > height ? "landscape" : "portrait";
  }
  return `${width} × ${height}, ${orientation}`;
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) {
    return `${bytes} B`;
  }

  const units = ["KB", "MB", "GB", "TB"];
  let value = bytes / 1024;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  return `${value.toFixed(value >= 10 ? 1 : 2)} ${units[unit]}`;
}

function formatModifiedAt(timestamp: number): string {
  return new Date(timestamp * 1000).toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

/** Every place where the same file is, also where one is missing. */
function PlaceList({ places }: { places: Place[] }) {
  return (
    <ul className="m-0 grid list-none gap-1.5 p-0">
      {places.map(({ relative_path: path, missing }) => (
        <li key={path}>
          {path}
          {missing && " (missing)"}
        </li>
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
  const listRef = useRef<HTMLDListElement>(null);
  // They open at the label's foot, which is often the end of what is in view.
  useEffect(() => listRef.current?.scrollIntoView({ block: "nearest" }), []);

  // The places of copies are not on the wall, and arrive a little later.
  const places = "places" in artwork ? artwork.places : [];
  const where: [string, ReactNode][] =
    places.length > 1
      ? [["Places", <PlaceList key="places" places={places} />]]
      : [
          ["File", artwork.filename],
          ["Folder", artwork.folder || "Art root"],
        ];
  const rows: [string, ReactNode][] = [
    ...where,
    ["Dimensions", dimensionsLabel(artwork)],
    [
      "Format",
      `${artwork.format ?? "Unknown"}, ${formatFileSize(artwork.file_size)}`,
    ],
    ["Modified", formatModifiedAt(artwork.modified_at)],
  ];

  return (
    <dl
      ref={listRef}
      className="mb-2.5 mt-0 grid scroll-mb-5 grid-cols-[92px_minmax(0,1fr)] gap-x-3 gap-y-1.5 text-[0.9375rem] leading-[1.35]"
    >
      {rows.map(([term, value]) => (
        <div key={term} className="contents">
          <dt className="text-(--surface-soft)">{term}</dt>
          <dd className="m-0 [overflow-wrap:anywhere]">{value}</dd>
        </div>
      ))}
    </dl>
  );
}
