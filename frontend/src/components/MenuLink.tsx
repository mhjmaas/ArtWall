import { useId, type Ref } from "react";
import { ChevronIcon } from "@/components/icons";
import { followInPage, type PageLink } from "@/lib/navigation/routing";

interface MenuLinkProps {
  link: PageLink;
  /** What stands under the name, if there is something to tell. */
  line?: string | null;
  /** The line says that something is wrong. */
  trouble?: boolean;
  /** Cut the line off where the row ends, for a name of any length in it. */
  oneLine?: boolean;
  ref?: Ref<HTMLAnchorElement>;
}

/** A row of the menu that leads to a page. The line describes the link, so that its
 * name stays the same whatever the line tells. */
export default function MenuLink({
  link,
  line,
  trouble = false,
  oneLine = false,
  ref,
}: MenuLinkProps) {
  const id = useId();
  return (
    <a
      ref={ref}
      href={link.href}
      className="menu-row menu-link"
      aria-labelledby={`${id}-name`}
      aria-describedby={line ? `${id}-line` : undefined}
      onClick={followInPage(link.onOpen)}
    >
      <span className="menu-words">
        <b id={`${id}-name`}>{link.name}</b>
        {line && (
          <small
            id={`${id}-line`}
            className={oneLine ? "truncate" : undefined}
            data-trouble={trouble || undefined}
            title={oneLine ? line : undefined}
          >
            {line}
          </small>
        )}
      </span>
      <ChevronIcon />
    </a>
  );
}
