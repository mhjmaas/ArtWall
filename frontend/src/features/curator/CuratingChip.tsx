import { followInPage, type PageLink } from "@/lib/navigation/routing";
import type { QueueStatus } from "./queueApi";
import { chipText } from "./queueWords";

/** On the ledge of wide screens, while the Curator works: how far it is, and the
 * way to its page. */
export default function CuratingChip({
  status,
  link,
}: {
  status: QueueStatus | null;
  link: PageLink;
}) {
  const text = status && chipText(status);
  if (!text) {
    return null;
  }
  return (
    <a
      href={link.href}
      className="button curating-chip tabular-nums"
      title="Open the Curator"
      onClick={followInPage(link.onOpen)}
    >
      {text}
    </a>
  );
}
