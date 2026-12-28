import {
  useEffect,
  useId,
  useRef,
  useState,
  type ReactNode,
  type Ref,
} from "react";
import { type Artwork } from "@/lib/api";
import { useLangOf } from "@/hooks/useLangOf";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { asError, reasonOf } from "@/lib/requestErrors";
import type { CompleteArtwork } from "@/lib/completeArtwork";
import { messages } from "./messages";
import FileDetails from "./FileDetails";
import { requestDeleteArtwork } from "./api";
import { PencilIcon } from "@/components/icons";
import QuestionDialog from "@/components/QuestionDialog";
import { nameKey } from "@/lib/searchText";
import { filterValue } from "@/lib/nameFilters";
import type { FilterState } from "@/lib/wallState";

interface ArtworkLabelProps {
  artwork: Artwork | CompleteArtwork;
  /** Show everything that matches one filter. */
  onOpenWall: (chosen: Partial<FilterState>) => void;
  /** Open the form. Null while that is not possible. */
  onEdit: (() => void) | null;
  /** Return to the wall after the artwork has been deleted. */
  onDeleted: () => void;
  editButtonRef?: Ref<HTMLButtonElement>;
  /** What the Curator did, above the file details. */
  curatorNotes?: ReactNode;
}

/** Sidecars may repeat a name. */
function distinct(names: string[]): string[] {
  return [...new Set(names)];
}

/** Tags that only differ in letter case or spaces are the same filter. */
function distinctTags(tags: string[]): string[] {
  const byKey = new Map(tags.map((tag) => [nameKey(tag), tag]));
  return [...byKey.values()];
}

/** The museum label: the art first, and the file only when asked for. */
export default function ArtworkLabel({
  artwork,
  onOpenWall,
  onEdit,
  onDeleted,
  editButtonRef,
  curatorNotes,
}: ArtworkLabelProps) {
  const [fileOpen, setFileOpen] = useState(false);
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<Error | null>(null);
  const fileDetailsId = useId();
  const fileDetailsRef = useRef<HTMLDivElement>(null);
  // They open at the label's foot, which is often the end of what is in view. They
  // have no height yet then, so what is in view follows them until they have it all.
  useEffect(() => {
    const details = fileDetailsRef.current;
    if (!fileOpen || !details) {
      return;
    }
    const observer = new ResizeObserver(() => {
      details.scrollIntoView({ block: "nearest" });
      if (details.clientHeight >= details.scrollHeight) {
        observer.disconnect();
      }
    });
    observer.observe(details);
    return () => observer.disconnect();
  }, [fileOpen]);
  const words = useMessages(messages);
  const sharedWords = useMessages(sharedMessages);
  const langOf = useLangOf();
  const { artist } = artwork;
  const nameLanguages =
    "names_in_other_languages" in artwork
      ? artwork.names_in_other_languages
      : {};
  const collections = distinct(artwork.collections);
  const tags = distinctTags(artwork.tags);
  // The style and the description are not on the wall, and arrive a little later.
  const complete = "description" in artwork;
  const style = complete ? artwork.style : null;
  const description = complete ? artwork.description : null;
  // Other pictures, such as photos of a family, have none to look for.
  const lacksArtist = !artist && complete && artwork.kind === "art";
  const deletable = "places" in artwork ? artwork : null;
  const remove = async () => {
    if (!deletable) {
      return;
    }
    setAsking(false);
    setProblem(null);
    setBusy(true);
    try {
      await requestDeleteArtwork(deletable);
    } catch (reason: unknown) {
      setProblem(asError(reason));
      setBusy(false);
      return;
    }
    onDeleted();
  };

  return (
    <section
      className="detail-label label-card"
      aria-label={words.label}
      aria-busy={!complete}
    >
      <h1 className="m-0 text-[1.6875rem] font-bold leading-[1.12] tracking-[-0.015em] text-balance"
        lang={langOf(artwork.title_language)}
      >
        {artwork.title}
      </h1>
      {(artist || lacksArtist) && (
        <p className="mb-0 mt-1.5 text-[1.1875rem] font-semibold leading-[1.3]">
          {artist ? (
            <button
              type="button"
              className="label-link label-link-quiet"
              onClick={() =>
                onOpenWall({ selectedArtists: [filterValue("artist", artist)] })
              }
            >
              {artist}
            </button>
          ) : (
            sharedWords.labels.none.artist
          )}
        </p>
      )}
      {artwork.year !== null && (
        <p className="m-0 text-[1.1875rem] leading-[1.3]">{artwork.year}</p>
      )}
      {style && (
        <p className="mb-0 mt-1 text-[1.0625rem] leading-[1.3]">
          <button
            type="button"
            className="label-link label-link-quiet"
            lang={langOf(nameLanguages[style])}
            onClick={() =>
              onOpenWall({ selectedStyles: [filterValue("style", style)] })
            }
          >
            {style}
          </button>
        </p>
      )}
      {description && (
        <p
          className="mb-0 mt-3.5 whitespace-pre-line text-[1.0625rem] leading-[1.45] text-pretty"
          lang={complete ? langOf(artwork.texts.description.language) : undefined}
        >
          {description}
        </p>
      )}
      {collections.length > 0 && (
        <ul
          className="mb-0 mt-2.5 flex list-none flex-wrap gap-x-4 p-0"
          aria-label={words.collections}
        >
          {collections.map((name) => (
            <li key={name} className="min-w-0">
              <button
                type="button"
                className="label-link"
                lang={langOf(nameLanguages[name])}
                // An artwork's own collections are always its sidecar's.
                onClick={() =>
                  onOpenWall({
                    selectedCollections: [{ source: "sidecar", name }],
                  })
                }
              >
                {name}
              </button>
            </li>
          ))}
        </ul>
      )}
      {tags.length > 0 && (
        <ul
          className="mb-0 mt-2 flex list-none flex-wrap gap-x-3.5 gap-y-0.5 p-0 text-[0.9375rem] text-(--surface-soft)"
          aria-label={words.tags}
        >
          {tags.map((tag) => (
            <li key={tag} className="min-w-0">
              <button
                type="button"
                className="label-link label-link-quiet"
                lang={langOf(nameLanguages[tag])}
                onClick={() => onOpenWall({ selectedTags: [tag] })}
              >
                {tag}
              </button>
            </li>
          ))}
        </ul>
      )}
      {curatorNotes}
      <div
        className={`flex items-center justify-between gap-4 border-t border-label-line ${curatorNotes ? "" : "mt-3"}`}
      >
        <button
          type="button"
          className="flex h-11.5 cursor-pointer items-center gap-2.5 pb-px font-semibold text-(--surface-soft) hover:text-(--surface-ink)"
          aria-expanded={fileOpen}
          aria-controls={fileDetailsId}
          onClick={() => setFileOpen(!fileOpen)}
        >
          {fileOpen ? words.file.hide : words.file.show}
          <svg
            viewBox="0 0 16 16"
            className={`size-3.5 ${fileOpen ? "rotate-180" : ""}`}
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            aria-hidden="true"
          >
            <path d="M2 5l6 6 6-6" />
          </svg>
        </button>
        {/* Not really disabled, because that would drop the keyboard focus. */}
        <button
          ref={editButtonRef}
          type="button"
          className="label-edit"
          aria-disabled={onEdit === null}
          onClick={() => onEdit?.()}
        >
          <PencilIcon />
          {lacksArtist ? words.addDetails : words.edit}
        </button>
      </div>
      <div
        id={fileDetailsId}
        className="expandable"
        data-open={fileOpen || undefined}
        aria-hidden={!fileOpen}
      >
        <div ref={fileDetailsRef} className="scroll-mb-2.5">
          <FileDetails artwork={artwork} />
          {deletable && (
            <div className="mt-3 flex justify-end">
              <button
                type="button"
                className="text-link"
                aria-busy={busy}
                aria-disabled={busy || undefined}
                onClick={() => {
                  if (!busy) {
                    setAsking(true);
                  }
                }}
              >
                {busy ? words.deleting.busy : words.deleting.start}
              </button>
            </div>
          )}
          {problem && (
            <p role="alert" className="edit-problem">
              {reasonOf(problem, sharedWords)}
            </p>
          )}
          {asking && deletable && (
            <QuestionDialog
              title={words.deleting.question(artwork.title)}
              text={words.deleting.warning(
                deletable.places.map(({ relative_path }) => relative_path),
              )}
              keepLabel={words.deleting.keep}
              onKeep={() => setAsking(false)}
              confirmLabel={words.deleting.start}
              onConfirm={() => void remove()}
            />
          )}
        </div>
      </div>
    </section>
  );
}
