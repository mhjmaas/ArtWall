import { useState, type FormEvent } from "react";
import { errorMessage, RequestError } from "@/lib/requestErrors";
import { saveSearch, savingObstacle } from "@/features/filters/lib/savedSearches";
import type { FilterState } from "@/lib/wallState";

interface SaveSearchProps {
  filters: FilterState;
  onSaved: (name: string) => void;
  onCancel: () => void;
}

/** Ask for a name, and what to do when it is taken. */
export default function SaveSearch({
  filters,
  onSaved,
  onCancel,
}: SaveSearchProps) {
  const [name, setName] = useState("");
  const [taken, setTaken] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const trimmed = name.trim();
  // The filters can still change while this asks.
  const obstacle = savingObstacle(filters);

  const save = async (replace: boolean) => {
    if (!trimmed || saving || obstacle) {
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await saveSearch(trimmed, filters, replace);
      onSaved(trimmed);
    } catch (reason: unknown) {
      setSaving(false);
      if (reason instanceof RequestError && reason.status === 409) {
        setTaken(true);
      } else {
        // Someone else may have deleted what was to be replaced.
        setTaken(false);
        setError(`It could not be saved. ${errorMessage(reason)}`);
      }
    }
  };
  const submit = (event: FormEvent) => {
    event.preventDefault();
    void save(false);
  };

  return (
    <form
      className="drawer-form"
      aria-label="Save as collection"
      aria-busy={saving}
      onSubmit={submit}
      onKeyDown={(event) => {
        if (event.key === "Escape") {
          event.preventDefault();
          onCancel();
        }
      }}
    >
      <label className="drawer-form-name">
        <span className="font-bold">Collection name</span>
        <input
          className="input-field"
          value={name}
          maxLength={120}
          autoComplete="off"
          autoFocus
          readOnly={saving}
          aria-invalid={taken}
          onChange={(event) => {
            setName(event.target.value);
            setTaken(false);
          }}
        />
      </label>
      <div className="flex gap-2">
        <button
          type="submit"
          className="button button-filled"
          disabled={!trimmed || obstacle !== null}
        >
          Save
        </button>
        <button type="button" className="button" onClick={onCancel}>
          Cancel
        </button>
      </div>
      {obstacle && <p className="drawer-form-note">{obstacle}</p>}
      {taken && !obstacle && (
        <p role="alert" className="drawer-form-note">
          A saved search named “{trimmed}” exists already. Choose another name, or{" "}
          <button
            type="button"
            className="text-link"
            onClick={() => void save(true)}
          >
            replace it
          </button>
        </p>
      )}
      {error && (
        <p role="alert" className="drawer-form-note">
          {error}
        </p>
      )}
    </form>
  );
}
