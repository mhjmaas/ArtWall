import PickRow from "@/components/PickRow";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { reasonOf } from "@/lib/requestErrors";
import { messages } from "./messages";
import { useFileNames } from "./useFileNames";

/** Switches the reading of the artist, title, and year from file names. */
export default function FileNamesRow() {
  const words = useMessages(messages);
  const shared = useMessages(sharedMessages);
  const { names, loadError, reload, switchError, switchingTo, change } =
    useFileNames();
  if (loadError) {
    return (
      <div role="alert" className="mt-4">
        <p className="edit-problem">
          {words.notLoaded(reasonOf(loadError, shared))}
        </p>
        <button type="button" className="button mt-3" onClick={reload}>
          {shared.tryAgain}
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
        name={words.name}
        detail={switchingTo ? words.reading : words.detail(names)}
        checked={switchingTo ?? names.read}
        onChange={change}
      />
      {switchError && (
        <p role="alert" className="edit-problem">
          {words.notChanged(reasonOf(switchError, shared))}
        </p>
      )}
    </div>
  );
}
