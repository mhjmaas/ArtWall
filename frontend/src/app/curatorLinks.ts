import type { QueueLinks } from "@/features/curator/queueLinks";
import { isLanguage } from "@/lib/language/language";
import { detailPath, wallPath } from "@/lib/navigation/routing";
import { initialFilters, type FilterState } from "@/lib/wallState";
import type { useNavigation } from "./useNavigation";

/** The ways from the Curator's page to the wall, whatever its filters were, and to a
 * work. */
export function curatorLinks({
  openWall,
  openDetailFromCurator,
}: Pick<
  ReturnType<typeof useNavigation>,
  "openWall" | "openDetailFromCurator"
>): QueueLinks {
  const wallWith = (only: Partial<FilterState>) => {
    const filters = { ...initialFilters, ...only };
    return { href: wallPath(filters), onOpen: () => openWall(filters) };
  };
  return {
    status: (status) => wallWith({ selectedStatuses: [status] }),
    untranslated: (language) =>
      wallWith({ untranslated: isLanguage(language) ? language : null }),
    work: (id) => ({
      href: detailPath(id, initialFilters),
      onOpen: () => openDetailFromCurator(id),
    }),
  };
}
