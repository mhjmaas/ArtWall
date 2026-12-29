import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { reasonOf } from "@/lib/requestErrors";
import { messages } from "./messages";
import type { Lookup } from "./useLookup";

/** What there is to know about the details that the chosen result still lacks. */
export function useChosenNote({ missingDetails }: Lookup): string | null {
  const words = useMessages(messages);
  const shared = useMessages(sharedMessages);
  if (missingDetails === null) {
    return null;
  }
  return missingDetails === "loading"
    ? words.loadingDetails
    : words.detailsNotLoaded(reasonOf(missingDetails, shared));
}
