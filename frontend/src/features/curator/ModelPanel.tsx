import { useId, useState } from "react";
import EditField from "@/components/EditField";
import { AT_ONCE, type CuratorModel, type ModelSettings } from "./api";
import ModelTestResult from "./ModelTestResult";
import type { CuratorModelState } from "./useCuratorModel";

type TextField = "address" | "model" | "key";

interface Draft {
  address: string;
  model: string;
  /** A new key, which is not shown again once it is stored. */
  key: string;
}

const draftOf = (model: CuratorModel): Draft => ({
  address: model.address,
  model: model.model,
  key: "",
});

/** The settings of the Curator's model, saved as they are made, and its test. */
export default function ModelPanel({ state }: { state: CuratorModelState }) {
  const { model, loadError } = state;
  if (loadError) {
    return (
      <p role="alert" className="edit-problem">
        The Curator’s model could not be loaded. {loadError}
      </p>
    );
  }
  // Keyed, so that the fields start again once the model is removed.
  return (
    model && <ModelForm key={state.removals} state={state} model={model} />
  );
}

function ModelForm({
  state,
  model,
}: {
  state: CuratorModelState;
  model: CuratorModel;
}) {
  const { problems, save, names } = state;
  const [draft, setDraft] = useState<Draft>(() => draftOf(model));
  const namesId = useId();
  const picturesTextId = useId();
  const atOnceTextId = useId();

  /** What is typed, to save when a field is left. */
  const typed = (): ModelSettings => ({
    address: draft.address,
    model: draft.model,
    show_pictures: model.show_pictures,
    at_once: model.at_once,
    ...(draft.key.trim() ? { key: draft.key } : {}),
  });
  /** What is stored with one change, for a control that saves at once. */
  const stored = (changes: Partial<ModelSettings>): ModelSettings => ({
    address: model.address,
    model: model.model,
    show_pictures: model.show_pictures,
    at_once: model.at_once,
    ...changes,
  });
  // The test names the setting that it found wrong, unless saving has more to say.
  const wrong = model.test?.problem;
  const testProblem = model.test?.lines[0]?.note;
  const problemOf = (name: TextField) =>
    problems[name] ?? (wrong === name ? testProblem : undefined);

  /** Save what was typed in a field, once it is left. */
  const leave = (name: TextField) => {
    const changed =
      name === "key" ? draft.key.trim() !== "" : draft[name].trim() !== model[name];
    if (changed) {
      void save(typed()).then((saved) => {
        if (saved && name === "key") {
          setDraft((latest) => ({ ...latest, key: "" }));
        }
      });
    }
  };

  const field = (
    name: TextField,
    label: string,
    placeholder: string,
    extra: { list?: string } = {},
  ) => (
    <EditField label={label} origin={null} problem={problemOf(name)}>
      {(control) => (
        <input
          {...control}
          {...extra}
          className="edit-input"
          // Browsers offer the user's saved passwords for a plain one.
          type={name === "key" ? "password" : "text"}
          autoComplete={name === "key" ? "new-password" : "off"}
          autoCapitalize="off"
          spellCheck={false}
          inputMode={name === "address" ? "url" : undefined}
          enterKeyHint="done"
          placeholder={placeholder}
          value={draft[name]}
          onChange={(event) =>
            setDraft((latest) => ({ ...latest, [name]: event.target.value }))
          }
          onBlur={() => leave(name)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.nativeEvent.isComposing) {
              leave(name);
            }
          }}
        />
      )}
    </EditField>
  );

  return (
    <div className="model-form">
      {field("address", "Address", "http://192.168.1.20:8000/v1")}
      <div className="model-pair">
        <div>
          {field("model", "Model", "Name of the model", { list: namesId })}
          <datalist id={namesId}>
            {names.map((name) => (
              <option key={name} value={name} />
            ))}
          </datalist>
        </div>
        <div>
          {field(
            "key",
            "API key, if it needs one",
            model.has_key ? "A key is stored" : "No key needed",
          )}
          {model.has_key && !draft.key && (
            <button
              type="button"
              className="text-link"
              onClick={() => void save(stored({ key: null }))}
            >
              Remove the stored key
            </button>
          )}
        </div>
      </div>
      <div className="switch-row">
        <span>
          <span>Show it the pictures</span>
          <small id={picturesTextId}>
            Better at styles and tags, and at telling similar works apart. A
            small copy is sent.
          </small>
        </span>
        <button
          type="button"
          className="switch"
          role="switch"
          aria-checked={model.show_pictures}
          aria-label="Show it the pictures"
          aria-describedby={picturesTextId}
          onClick={() =>
            void save(stored({ show_pictures: !model.show_pictures }))
          }
        />
      </div>
      <div className="switch-row">
        <span>
          <span>Works at the same time</span>
          <small id={atOnceTextId}>
            More is faster, and asks more of the machine that runs the model.
          </small>
        </span>
        <select
          className="input-field model-at-once"
          aria-label="Works at the same time"
          aria-describedby={atOnceTextId}
          value={model.at_once}
          onChange={(event) => {
            const chosen = AT_ONCE.find(
              (count) => String(count) === event.target.value,
            );
            if (chosen) {
              void save(stored({ at_once: chosen }));
            }
          }}
        >
          {AT_ONCE.map((count) => (
            <option key={count} value={count}>
              {count}
            </option>
          ))}
        </select>
      </div>
      {state.changeError && (
        <p role="alert" className="edit-problem">
          {state.changeError}
        </p>
      )}
      <ModelTestResult state={state} model={model} />
      <p className="model-sent">
        {model.show_pictures
          ? "Names, folders and pictures of your art go to this address only."
          : "Names and folders of your art go to this address only."}{" "}
        Titles and artists also go to your metadata sources. Nothing goes there
        until you test the model or the Curator starts.
      </p>
      {(model.address || model.model || model.has_key) && (
        <button type="button" className="text-link" onClick={state.remove}>
          Remove the model
        </button>
      )}
    </div>
  );
}
