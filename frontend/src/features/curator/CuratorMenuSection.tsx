import { followInPage, type PageLink } from "@/lib/navigation/routing";
import type { QueueStatus } from "./queueApi";
import { menuLine } from "./queueWords";
import { useStoredModel } from "./useStoredModel";

/** In the menu: how far the Curator is, or what it works with, and the way to its
 * page. */
export default function CuratorMenuSection({
  link,
  queue,
}: {
  link: PageLink;
  queue: QueueStatus | null;
}) {
  // Without the line, which only says more, the way to the page still works.
  const { model } = useStoredModel();
  const line =
    (model?.connected && queue && menuLine(queue)) ||
    (model &&
      (model.connected
        ? `Works with ${model.model}`
        : "No model connected yet"));
  return (
    <section className="menu-section">
      <h2>Curator</h2>
      {line && <p>{line}</p>}
      <a
        href={link.href}
        className="button w-full"
        onClick={followInPage(link.onOpen)}
      >
        {link.name}
      </a>
    </section>
  );
}
