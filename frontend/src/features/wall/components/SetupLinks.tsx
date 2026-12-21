import { followInPage, type PageLink } from "@/lib/navigation/routing";
import { MenuSection } from "./WallMenu";

/** The ways from the menu to the pages with settings. */
export default function SetupLinks({ links }: { links: PageLink[] }) {
  return (
    <MenuSection title="Setup">
      <div className="flex flex-col gap-2">
        {links.map(({ name, href, onOpen }) => (
          <a
            key={name}
            href={href}
            className="button w-full"
            onClick={followInPage(onOpen)}
          >
            {name}
          </a>
        ))}
      </div>
    </MenuSection>
  );
}
