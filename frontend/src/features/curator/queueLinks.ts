/** Where the Curator's page leads to. */

import type { CurationStatus } from "@/lib/curation";

interface QueueLink {
  href: string;
  onOpen: () => void;
}

export interface QueueLinks {
  /** The wall with the works of a status. */
  status: (status: CurationStatus) => QueueLink;
  /** The wall with the works that could not be translated into a language. */
  untranslated: (language: string) => QueueLink;
  /** The page of a work. */
  work: (id: string) => QueueLink;
}
