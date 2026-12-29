import { useId, type ReactNode } from "react";
import EditField from "@/components/EditField";
import { useLangOf } from "@/hooks/useLangOf";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { keptWords } from "@/lib/told";
import { AT_ONCE, type CuratorModel } from "./api";
import { messages } from "./language/messages";
import ModelConnection from "./ModelConnection";
import { misses, whyNoTest, wrongPart } from "./modelLink";
import ModelPicker from "./ModelPicker";
import ModelTestResult from "./ModelTestResult";
import type { CuratorModelState } from "./useCuratorModel";
import { useModelDraft, type TextField } from "./useModelDraft";

interface ModelPanelProps {
  state: CuratorModelState;
  /** What the model can do now that it is connected. */
  rest?: ReactNode;
}

/** The settings of the Curator's model, saved as they are made, and its test. */
export default function ModelPanel({ state, rest }: ModelPanelProps) {
  const words = useMessages(messages).model;
  const { model, loadError } = state;
  if (loadError) {
    return (
      <p role="alert" className="edit-problem">
        {words.notLoaded(loadError)}
      </p>
    );
  }
  // Keyed, so that the fields start again once the model is removed.
  return (
    model && (
      <ModelForm key={state.removals} state={state} model={model} rest={rest} />
    )
  );
}

function ModelForm({
  state,
  model,
  rest,
}: ModelPanelProps & { model: CuratorModel }) {
  const words = useMessages(messages);
  const langOf = useLangOf();
  const shared = useMessages(sharedMessages);
  const { fields, pictures, atOnce } = words.model;
  const { problems, save } = state;
  const { draft, link, typing, typed, change, leave, choose } = useModelDraft(
    state,
    model,
  );
  const linkId = useId();
  const picturesTextId = useId();
  const atOnceTextId = useId();

  /** What the last test found wrong with a setting. */
  const foundWrong = (name: TextField) => {
    const note = model.test?.problem === name && model.test.lines[0]?.note;
    // What an earlier Artwall kept as a sentence is in English.
    return note ? (
      <span lang={typeof note === "string" ? langOf("en") : undefined}>
        {keptWords(note, shared)}
      </span>
    ) : undefined;
  };
  // The words under the fields tell what is wrong with this one.
  const wrong = wrongPart(link);

  const field = (
    name: TextField,
    label: string,
    placeholder: string,
    found?: ReactNode,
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
          onChange={(event) => change(name, event.target.value)}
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
        {field("address", fields.address, "http://192.168.1.20:8000/v1")}
        <div>
          {field(
            "key",
            fields.key,
            model.has_key ? fields.keyStored : fields.noKey,
            // Some addresses only ask for it when the model is to answer.
            link.state === "connected" ? foundWrong("key") : undefined,
          )}
          {model.has_key && !draft.key && (
            <button
              type="button"
              className="text-link"
              onClick={() => void save({ ...typed(), key: null })}
            >
              {words.model.removeKey}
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
        field("model", fields.model, fields.modelName, foundWrong("model"))
      ) : (
        <EditField
          label={fields.model}
          origin={null}
          problem={
            problems.model ??
            (misses(link, model.model)
              ? words.model.gone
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
              onChoose={choose}
            />
          )}
        </EditField>
      )}
      <div className="switch-row">
        <span>
          <span>{pictures.name}</span>
          <small id={picturesTextId}>{pictures.hint}</small>
        </span>
        <button
          type="button"
          className="switch"
          role="switch"
          aria-checked={model.show_pictures}
          aria-label={pictures.name}
          aria-describedby={picturesTextId}
          onClick={() => void save({ show_pictures: !model.show_pictures })}
        />
      </div>
      <div className="switch-row">
        <span>
          <span>{atOnce.name}</span>
          <small id={atOnceTextId}>{atOnce.hint}</small>
        </span>
        <select
          className="edit-input select-field model-at-once"
          aria-label={atOnce.name}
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
          words.test,
        )}
      />
      {rest}
      <p className="model-sent">{words.model.sent(model.show_pictures)}</p>
      {(model.address || model.model || model.has_key) && (
        <button type="button" className="text-link" onClick={state.remove}>
          {words.model.remove}
        </button>
      )}
    </div>
  );
}
