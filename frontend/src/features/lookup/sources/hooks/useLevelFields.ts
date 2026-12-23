import {
  draftOf,
  LEFT_SETTINGS,
  saveSource,
  type Source,
} from "@/features/lookup/sources/api";
import { CONTACT_LEVEL, WEB_LEVEL } from "@/features/lookup/sources/levels";
import {
  useSavedFields,
  type FieldTexts,
  type SavedFields,
} from "@/features/lookup/useSavedFields";
import type { WebSearchState } from "@/features/lookup/web/useWebSearch";
import type { Contact } from "./useContact";
import type { SourceListState } from "./useSourceList";

const HEADER = ["header_name", "header_value"];

/** What of a source is saved by leaving it. */
function leftTexts(source: Source | null): FieldTexts {
  const draft = draftOf(source);
  return Object.fromEntries(LEFT_SETTINGS.map((name) => [name, draft[name]]));
}

/**
 * The fields of the open level that are saved by leaving them: how often Artwall asks a
 * source with its extra header, how much web search may search, or the contact address.
 */
export function useLevelFields(
  level: string | null,
  sources: SourceListState,
  web: WebSearchState,
  contact: Contact,
): SavedFields {
  const source = sources.list?.find(({ id }) => id === level) ?? null;
  return useSavedFields(
    level === CONTACT_LEVEL
      ? {
          about: level,
          stored: { address: contact.address ?? "" },
          save: ({ address = "" }) => contact.save(address.trim()),
        }
      : level === WEB_LEVEL
        ? {
            // Another service has other limits.
            about: `${level} ${web.web?.engine}`,
            stored: web.limits.stored,
            save: web.limits.save,
          }
        : {
            about: level ?? "",
            stored: leftTexts(source),
            together: HEADER,
            save: (values) => saveLeft(sources, level, values),
          },
  );
}

async function saveLeft(
  { update }: SourceListState,
  id: string | null,
  values: FieldTexts,
): Promise<void> {
  if (id === null) {
    return;
  }
  await update(id, async (latest) => {
    const stored = leftTexts(latest);
    const differs = Object.entries(values).some(
      ([name, value]) => value.trim() !== stored[name],
    );
    return differs
      ? saveSource(latest, { ...draftOf(latest), ...values })
      : latest;
  });
}
