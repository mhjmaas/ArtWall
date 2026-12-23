import { ChevronIcon } from "@/components/icons";
import { followInPage, type PageLink } from "@/lib/navigation/routing";

/** At the top of the menu: the way back to a first-time setup that waits. */
export default function FinishSettingUp({ link }: { link: PageLink }) {
  return (
    <a
      href={link.href}
      className="menu-finish"
      onClick={followInPage(link.onOpen)}
    >
      <span className="menu-waiting-dot" aria-hidden="true" />
      {link.name}
      <ChevronIcon />
    </a>
  );
}
