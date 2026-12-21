import { followInPage, type PageLink } from "@/lib/navigation/routing";
import { MenuSection } from "./WallMenu";

/** A page with settings; one that waits for the user is marked with a dot. */
export type SetupLink = PageLink & { waiting?: boolean };

/** The ways from the menu to the pages with settings. */
export default function SetupLinks({ links }: { links: SetupLink[] }) {
  return (
    <MenuSection title="Setup">
      <div className="flex flex-col gap-2">
        {links.map(({ name, href, onOpen, waiting }) => (
          <a
            key={name}
            href={href}
            className={waiting ? "button button-filled w-full" : "button w-full"}
            onClick={followInPage(onOpen)}
          >
            {waiting && <span className="menu-waiting-dot" aria-hidden="true" />}
            {name}
          </a>
        ))}
      </div>
    </MenuSection>
  );
}
