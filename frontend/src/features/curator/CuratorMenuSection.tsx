import { followInPage, type PageLink } from "@/lib/navigation/routing";
import type { QueueStatus } from "./queueApi";
import { menuLine } from "./queueWords";
import type { CuratorModel } from "./api";

/** In the menu: how far the Curator is, or what it works with, and the way to its
 * page. */
export default function CuratorMenuSection({
  link,
  model,
  queue,
  curateAgain,
}: {
  link: PageLink;
  /** The stored model, once it has loaded. */
  model: CuratorModel | null;
  queue: QueueStatus | null;
  /** Curate the works on the wall again, with a model: such as "Curate these 12
   * works". */
  curateAgain: { label: string; onOpen: () => void };
}) {
  // Without the line, which only says more, the way to the page still works.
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
      {model?.connected && (
        <button
          type="button"
          className="button mt-2.5 w-full"
          onClick={curateAgain.onOpen}
        >
          {curateAgain.label}
        </button>
      )}
    </section>
  );
}
