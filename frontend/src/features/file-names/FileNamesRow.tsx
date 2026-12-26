import PickRow from "@/components/PickRow";
import type { FileNames } from "./api";
import { useFileNames } from "./useFileNames";

/** How many pictures it is about, with one of their names. */
function countText({ pictures, named, example }: FileNames): string {
  if (!example) {
    return "For names like “Gustav Klimt - The Kiss (1908).jpg”. None of your pictures has one yet.";
  }
  const have = named === 1 ? "has a name" : "have names";
  return `${named.toLocaleString("en-GB")} of your ${pictures.toLocaleString("en-GB")} pictures ${have} like “${example}”.`;
}

/** What to know about it, before it is switched on or off. */
function detailText(names: FileNames): string {
  const wins = `${countText(names)} What you fill in yourself always wins.`;
  return names.read ? `${wins} Switching this off keeps what was read.` : wins;
}

/** Switches the reading of the artist, title, and year from file names. */
export default function FileNamesRow() {
  const { names, loadError, reload, switchError, switchingTo, change } =
    useFileNames();
  if (loadError) {
    return (
      <div role="alert" className="mt-4">
        <p className="edit-problem">
          Artwall could not tell whether it reads file names. {loadError}
        </p>
        <button type="button" className="button mt-3" onClick={reload}>
          Try again
        </button>
      </div>
    );
  }
  // Until it has loaded, the folders above it say that they are loading.
  if (!names) {
    return null;
  }
  return (
    <div className="mt-4" aria-busy={switchingTo !== null}>
      <PickRow
        name="Read the artist, title and year from file names"
        detail={switchingTo ? "Reading the names…" : detailText(names)}
        checked={switchingTo ?? names.read}
        onChange={change}
      />
      {switchError && (
        <p role="alert" className="edit-problem">
          This could not be changed. {switchError}
        </p>
      )}
    </div>
  );
}
