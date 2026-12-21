import { useId, useState } from "react";
import EditField from "@/components/EditField";
import { AT_ONCE, type CuratorModel, type ModelSettings } from "./api";
import ModelConnection from "./ModelConnection";
import {
  listsNone,
  misses,
  whyNoTest,
  type ModelLink,
} from "./modelLink";
import ModelPicker from "./ModelPicker";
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
  const { problems, save } = state;
  const [draft, setDraft] = useState<Draft>(() => draftOf(model));
  // What the stored address has says nothing about another one that is typed.
  const changing =
    draft.address.trim() !== model.address || draft.key.trim() !== "";
  const link: ModelLink = changing ? { state: "none" } : state.link;
  const typing = listsNone(link);
  const linkId = useId();
  const picturesTextId = useId();
  const atOnceTextId = useId();

  /** What is typed, to save when a field is left. */
  const typed = (): Partial<ModelSettings> => ({
    address: draft.address,
    ...(typing ? { model: draft.model } : {}),
    ...(draft.key.trim() ? { key: draft.key } : {}),
  });
  /** What the last test found wrong with a setting. */
  const foundWrong = (name: TextField) =>
    model.test?.problem === name ? model.test.lines[0]?.note : undefined;
  // The words under the fields tell what is wrong with this one.
  const wrong = link.state === "trouble" ? link.problem.part : null;

  /** Save what was typed in a field, once it is left. */
  const leave = (name: TextField) => {
    const changed =
      name === "key" ? draft.key.trim() !== "" : draft[name].trim() !== model[name];
    // Also when it is as stored again, which settles what was wrong with it.
    if (changed || Object.keys(problems).length > 0) {
      const sent = typed();
      void save(sent).then((saved) => {
        // Once it is stored, a key is not shown again. It may have waited for
        // the address to be right.
        if (saved && sent.key) {
          setDraft((latest) =>
            latest.key === sent.key ? { ...latest, key: "" } : latest,
          );
        }
      });
    }
  };

  const field = (
    name: TextField,
    label: string,
    placeholder: string,
    found?: string,
  ) => (
    <EditField label={label} origin={null} problem={problems[name] ?? found}>
      {(control) => (
        <input
          {...control}
          aria-invalid={control["aria-invalid"] || wrong === name}
          aria-describedby={
            control["aria-describedby"] ?? (wrong === name ? linkId : undefined)
          }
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
      <div className="model-pair">
        {field("address", "Address", "http://192.168.1.20:8000/v1")}
        <div>
          {field(
            "key",
            "API key, if it needs one",
            model.has_key ? "A key is stored" : "No key needed",
            // Some addresses only ask for it when the model is to answer.
            link.state === "connected" ? foundWrong("key") : undefined,
          )}
          {model.has_key && !draft.key && (
            <button
              type="button"
              className="text-link"
              onClick={() => void save({ ...typed(), key: null })}
            >
              Remove the stored key
            </button>
          )}
        </div>
      </div>
      <ModelConnection
        wordsId={linkId}
        link={link}
        onTryAgain={state.connectAgain}
      />
      {typing ? (
        field("model", "Model", "Name of the model", foundWrong("model"))
      ) : (
        <EditField
          label="Model"
          origin={null}
          problem={
            problems.model ??
            (misses(link, model.model)
              ? "The address no longer has this model. Choose another one."
              : undefined)
          }
        >
          {(control) => (
            <ModelPicker
              // So that an open list closes when the connection changes.
              key={link.state}
              control={control}
              link={link}
              value={model.model}
              onChoose={(name) => {
                setDraft((latest) => ({ ...latest, model: name }));
                void save({ model: name });
              }}
            />
          )}
        </EditField>
      )}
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
          onClick={() => void save({ show_pictures: !model.show_pictures })}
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
          className="edit-input select-field model-at-once"
          aria-label="Works at the same time"
          aria-describedby={atOnceTextId}
          value={model.at_once}
          onChange={(event) => {
            const chosen = AT_ONCE.find(
              (count) => String(count) === event.target.value,
            );
            if (chosen) {
              void save({ at_once: chosen });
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
      <ModelTestResult
        state={state}
        model={model}
        whyNot={whyNoTest(
          link,
          draft.address.trim(),
          typing ? draft.model.trim() : model.model,
        )}
      />
      <p className="model-sent">
        {model.show_pictures
          ? "Names, folders and pictures of your art go to this address only."
          : "Names and folders of your art go to this address only."}{" "}
        Titles and artists also go to your metadata sources.
      </p>
      {(model.address || model.model || model.has_key) && (
        <button type="button" className="text-link" onClick={state.remove}>
          Remove the model
        </button>
      )}
    </div>
  );
}
