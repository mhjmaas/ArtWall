import { isPlainLeftClick } from "@/lib/navigation/routing";
import { MenuSection } from "./WallMenu";

interface SetupLinksProps {
  sourcesHref: string;
  onOpenSources: () => void;
}

/** The ways from the menu to the pages with settings. */
export default function SetupLinks({
  sourcesHref,
  onOpenSources,
}: SetupLinksProps) {
  return (
    <MenuSection title="Setup">
      <a
        href={sourcesHref}
        className="button w-full"
        onClick={(event) => {
          if (isPlainLeftClick(event)) {
            event.preventDefault();
            onOpenSources();
          }
        }}
      >
        Metadata sources
      </a>
    </MenuSection>
  );
}
