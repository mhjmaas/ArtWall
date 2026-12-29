import { useId } from "react";
import SavedField from "@/features/lookup/SavedField";
import type { SavedFields } from "@/features/lookup/useSavedFields";
import { useMessages } from "@/hooks/useMessages";
import type { WebSearch } from "./api";
import ConnectionFields from "./ConnectionFields";
import { messages } from "./messages";
import type { WebSearchState } from "./useWebSearch";
import WebSearchTester from "./WebSearchTester";
import { usedWords } from "./words";

interface WebSearchLevelProps {
  web: WebSearch;
  state: WebSearchState;
  /** How much it may search. */
  fields: SavedFields;
}

/** The settings of web search: its service, how much it may search, and a test. */
export default function WebSearchLevel({
  web,
  state,
  fields,
}: WebSearchLevelProps) {
  const words = useMessages(messages);
  const { engine } = state.connection;
  return (
    <>
      {state.error && (
        <p role="alert" className="edit-problem">
          {state.error}
        </p>
      )}
      <p className="source-about">{words.about}</p>
      <ConnectionFields web={web} connection={state.connection} />
      <WebLimits web={web} state={state} fields={fields} />
      <WebSearchTester
        // Each service has a test of its own.
        key={engine}
        web={web}
        engine={engine}
        onTested={state.replace}
      />
    </>
  );
}

function WebLimits({
  web,
  state: { connection, limits },
  fields,
}: WebSearchLevelProps) {
  const words = useMessages(messages);
  const { starting } = limits;
  const usedId = useId();
  const common = {
    // What is typed is for the service that is in use, and stays while the other one is
    // only shown.
    fields: starting ? { ...fields, values: starting, problems: {} } : fields,
    noteId: usedId,
    inputMode: "numeric" as const,
    // Those of a service that is not in use yet are what it starts with.
    readOnly: starting !== null,
  };
  return (
    <>
      <h3 className="source-heading">{words.limits.title}</h3>
      <div className="source-pair">
        <SavedField
          {...common}
          name="per_work"
          label={words.limits.perWork}
        />
        <SavedField
          {...common}
          name="per_month"
          label={words.limits.perMonth}
          placeholder={words.limits.none}
        />
      </div>
      <p id={usedId} className="edit-note source-note">
        {usedWords(web, connection.engine, words)}
      </p>
    </>
  );
}
