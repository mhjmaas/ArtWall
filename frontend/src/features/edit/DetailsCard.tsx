import {
  useEffect,
  useId,
  useLayoutEffect,
  useRef,
  type ReactNode,
  type Ref,
} from "react";
import { SearchIcon } from "@/components/icons";
import { useMessages } from "@/hooks/useMessages";
import type { ChosenResult } from "@/features/edit/found/chosenResult";
import DetailsFields from "./DetailsFields";
import EditNotes from "./EditNotes";
import FillBox from "@/features/edit/found/FillBox";
import { messages } from "./messages";
import type { KindTold } from "@/lib/completeArtwork";
import type { FolderKind } from "./folderKind";
import type { DetailsForm } from "./useDetailsForm";

interface DetailsCardProps {
  /** Ties the form to its Save button, which is not in it. */
  id: string;
  heading: string;
  /** What saving does, below the fields. */
  note: string | null;
  form: DetailsForm;
  /** Null while the kind goes by the folder alone, which is asked itself. */
  folderKind: FolderKind | null;
  kindTold?: KindTold;
  kindRef?: Ref<HTMLDivElement>;
  /** Counts how often saving was held up by a field that is not right. */
  stops: number;
  /** The result that was picked from the lookup. */
  chosen: ChosenResult | null;
  lookupOpen: boolean;
  onLookup: () => void;
  /** The results hang beside the form, with what can be done with the one picked. */
  resultsBeside: boolean;
  onEscape: () => void;
  lookupButtonRef: Ref<HTMLButtonElement>;
  /** What there is to know before the fields. */
  first?: ReactNode;
  /** Where the picture goes, before the fields. */
  place?: ReactNode;
  /** What more there is to know, after the fields. */
  end?: ReactNode;
  /** Stays in view at the foot of the card, with the buttons and what they say. */
  foot: ReactNode;
  ref?: Ref<HTMLElement>;
}

/** The card with the form for details, and the way to the lookup. */
export default function DetailsCard({
  id,
  heading,
  note,
  form,
  folderKind,
  kindTold,
  kindRef,
  stops,
  chosen,
  lookupOpen,
  onLookup,
  resultsBeside,
  onEscape,
  lookupButtonRef,
  first,
  place,
  end,
  foot,
  ref,
}: DetailsCardProps) {
  const words = useMessages(messages);
  const headingId = useId();
  const formRef = useRef<HTMLFormElement>(null);
  const { saving } = form;

  // The form may come back after the lookup, which is no new problem.
  const shownStopsRef = useRef(stops);
  useLayoutEffect(() => {
    if (stops !== shownStopsRef.current) {
      shownStopsRef.current = stops;
      formRef.current
        ?.querySelector<HTMLElement>("[aria-invalid='true']")
        ?.focus();
    }
  }, [stops]);

  // They would light up again when the form comes back after the lookup.
  useEffect(() => form.forgetLit, []);

  return (
    <section
      ref={ref}
      className="edit-form label-card outline-none"
      aria-labelledby={headingId}
      aria-busy={saving}
      tabIndex={-1}
      onKeyDown={(event) => {
        // The page leaves the keys alone in a field.
        if (event.key === "Escape" && !event.defaultPrevented) {
          event.preventDefault();
          onEscape();
        }
      }}
    >
      <div className="lookup-head">
        <h1 id={headingId}>{heading}</h1>
        <button
          ref={lookupButtonRef}
          type="button"
          className="button"
          onClick={onLookup}
        >
          <SearchIcon className="size-4.5" />
          {lookupOpen
            ? words.closeLookup
            : chosen
              ? words.lookAgain
              : words.lookItUp}
        </button>
      </div>
      {first}
      {chosen && !resultsBeside && <FillBox chosen={chosen} />}
      {place}
      <form
        ref={formRef}
        id={id}
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          form.save();
        }}
      >
        <DetailsFields
          form={form}
          folderKind={folderKind}
          kindTold={kindTold}
          kindRef={kindRef}
          chosen={chosen}
        />
      </form>
      <EditNotes form={form} note={note} />
      {end}
      {foot}
    </section>
  );
}
