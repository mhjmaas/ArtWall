import { useId, useLayoutEffect, useRef, type ReactNode } from "react";
import EditField from "@/components/EditField";
import { useMediaQuery } from "@/hooks/useMediaQuery";
import { SIDE_BY_SIDE } from "@/features/lookup/layout";
import type { WebSearchState } from "./useWebSearch";
import type { Engine, WebSearch } from "./api";
import ConnectionFields from "./ConnectionFields";
import WebSearchTester from "./WebSearchTester";
import { usedWords } from "./words";

interface WebSearchFormProps {
  /** Ties the form to its Save button, which is not in it. */
  id: string;
  web: WebSearch;
  state: WebSearchState;
  /** Counts how often the user opened it, to bring it into view. */
  opened: number;
  /** Counts how often something was not accepted. */
  stops: number;
  onChoose: (engine: Engine) => void;
  onSave: () => void;
  onEscape: () => void;
  /** Stays in view at the foot of the card. */
  foot: ReactNode;
}

/** The settings of web search: its service, how much it may search, and a test. */
export default function WebSearchForm({
  id,
  web,
  state,
  opened,
  stops,
  onChoose,
  onSave,
  onEscape,
  foot,
}: WebSearchFormProps) {
  const { connection, limits } = state;
  const { engine } = connection;
  const headingId = useId();
  const usedId = useId();
  const cardRef = useRef<HTMLElement>(null);
  const sideBySide = useMediaQuery(SIDE_BY_SIDE);

  useLayoutEffect(() => {
    if (!sideBySide) {
      cardRef.current?.focus({ preventScroll: true });
      cardRef.current?.scrollIntoView({ block: "start" });
    }
  }, [opened]);

  useLayoutEffect(() => {
    if (stops > 0) {
      cardRef.current
        ?.querySelector<HTMLElement>(".web-limits [aria-invalid='true']")
        ?.focus();
    }
  }, [stops]);

  const field = (
    name: "per_work" | "per_month",
    label: string,
    placeholder?: string,
  ) => (
    <EditField label={label} origin={null} problem={limits.problems[name]}>
      {(control) => (
        <input
          {...control}
          aria-describedby={[control["aria-describedby"], usedId]
            .filter(Boolean)
            .join(" ")}
          className="edit-input"
          inputMode="numeric"
          autoComplete="off"
          placeholder={placeholder}
          // Those of a service that is not in use yet are what it starts with.
          readOnly={limits.saving || !limits.editable}
          value={limits.values[name]}
          onChange={(event) => limits.change({ [name]: event.target.value })}
        />
      )}
    </EditField>
  );

  return (
    <section
      ref={cardRef}
      className="source-card label-card outline-none"
      aria-labelledby={headingId}
      aria-busy={limits.saving}
      tabIndex={-1}
      onKeyDown={(event) => {
        // The page leaves the keys alone in a field.
        if (event.key === "Escape" && !event.defaultPrevented) {
          event.preventDefault();
          onEscape();
        }
      }}
    >
      <div className="source-title">
        <h2 id={headingId}>Web search</h2>
      </div>
      <p className="source-built-in">
        Off until you set it up, and only for the Curator. When none of your
        sources has a work, it can search the web, read the pages it finds, and
        compare their pictures with yours. That helps most with sketches and
        prints that no museum shows.
      </p>
      <ConnectionFields
        web={web}
        connection={connection}
        onChoose={onChoose}
      />
      <form
        id={id}
        className="web-limits"
        noValidate
        onSubmit={(event) => {
          event.preventDefault();
          onSave();
        }}
      >
        <h3>How much it may search</h3>
        <div className="source-pair">
          {field("per_work", "Searches for one work")}
          {field("per_month", "Searches in a month", "No limit")}
        </div>
        <p id={usedId} className="edit-note source-note">
          {usedWords(web, engine)}
        </p>
      </form>
      <WebSearchTester
        key={engine}
        web={web}
        engine={engine}
        onTested={state.replace}
      />
      {foot}
    </section>
  );
}
