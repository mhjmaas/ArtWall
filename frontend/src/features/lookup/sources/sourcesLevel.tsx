import { isConnected } from "@/features/lookup/web/api";
import WebSearchLevel from "@/features/lookup/web/WebSearchLevel";
import ContactLevel from "./ContactLevel";
import { CONTACT_LEVEL, NEW_LEVEL, WEB_LEVEL } from "./levels";
import { NewSource, OneSource } from "./OneSource";
import { SourcesProblem } from "./SourcesOverview";
import { TitleSwitch } from "./Switch";
import type { SourcesState } from "@/features/lookup/sources/hooks/useSources";
import { WIKIART_ID } from "./wikiArtApi";

const UP = "All sources";

/**
 * What the metadata sources show a level deeper, as Settings takes it: the way up, the
 * title with what stands beside it, and what is not saved yet. Nothing for the
 * overview, and for what is not there, such as a source that was removed.
 */
export function sourcesLevel(state: SourcesState, id: string | null) {
  const { list, loadError, form, fields } = state;
  if (id === null) {
    return undefined;
  }
  const level = { id, up: UP };
  if (loadError) {
    // The level may be there, so the user stays at it to try again.
    return {
      ...level,
      title: "Metadata sources",
      content: <SourcesProblem error={loadError} onRetry={state.reload} />,
    };
  }
  const { web, loadError: webLoadError } = state.web;
  if (!list || (id === WEB_LEVEL && !web && !webLoadError)) {
    return {
      ...level,
      title: "Metadata sources",
      content: <p role="status">Loading sources…</p>,
    };
  }
  if (id === CONTACT_LEVEL) {
    return {
      ...level,
      title: "Your contact address",
      content: (
        <ContactLevel contact={state.contact} fields={fields} sources={list} />
      ),
      fields,
    };
  }
  if (id === WEB_LEVEL) {
    if (!web) {
      return undefined;
    }
    return {
      ...level,
      title: "Web search",
      beside: isConnected(web) ? (
        <TitleSwitch
          name="web search"
          on={web.enabled}
          onChange={state.web.setEnabled}
        />
      ) : null,
      content: <WebSearchLevel web={web} state={state.web} fields={fields} />,
      fields,
    };
  }

  const formId = "source-form";
  const work = {
    changes: form.changes,
    saving: form.saving,
    error: form.error,
    formId,
  };
  if (id === NEW_LEVEL) {
    return {
      ...level,
      title: "New source",
      content: <NewSource state={state} formId={formId} />,
      startsInField: true,
      work: {
        ...work,
        note: "Its key stays on your Artwall server.",
        save: "Add source",
      },
    };
  }
  const { source } = form;
  if (!source) {
    return undefined;
  }
  return {
    ...level,
    title: source.name,
    beside:
      source.id === WIKIART_ID && !source.has_key ? null : (
        <TitleSwitch
          name={source.name}
          on={source.enabled}
          onChange={(on) => state.setEnabled(source, on)}
        />
      ),
    content: <OneSource source={source} state={state} formId={formId} />,
    fields,
    work:
      form.changes > 0
        ? { ...work, save: "Save source", onCancel: form.reset }
        : undefined,
  };
}
