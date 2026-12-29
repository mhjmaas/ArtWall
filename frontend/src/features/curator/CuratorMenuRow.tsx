import { useMessages } from "@/hooks/useMessages";
import { useEffect, useRef } from "react";
import MenuLink from "@/components/MenuLink";
import type { PageLink } from "@/lib/navigation/routing";
import type { CuratorModel } from "./api";
import QueueMenuProgress, { type QueueOffer } from "./QueueMenuProgress";
import { isUnderWay, type QueueState } from "./queueApi";
import { messages } from "./language/queue/messages";
import { menuLine } from "./queueWords";
import type { Queue } from "./useQueue";

/** What the menu offers to do about the queue, in the states where it does. */
const OFFERS: Partial<
  Record<QueueState, QueueOffer>
> = { working: "pause", paused: "continue", lost: "try-again" };

interface CuratorMenuRowProps {
  /** The Curator's page. */
  link: PageLink;
  /** The stored model, once it has loaded. */
  model: CuratorModel | null;
  queue: Queue;
  /** Curate the works that the filters choose, such as "Curate these 12 works";
   * null without filters, or when nothing matches. */
  curateThese: { label: string; onOpen: () => void } | null;
}

/** In the menu: what the Curator does, the way to its page, and while there is a
 * queue how far it is, with a way to pause it and go on. */
export default function CuratorMenuRow({
  link,
  model,
  queue,
  curateThese,
}: CuratorMenuRowProps) {
  const words = useMessages(messages);
  const linkRef = useRef<HTMLAnchorElement>(null);
  const { status } = queue;
  // The model is read once, and the queue tells when it is gone since.
  const connected = model?.connected && status?.state !== "no-model";
  const shown = connected ? status : null;
  let line: string | null = null;
  if (model && !connected) {
    line = words.menu.noModel;
  } else if (model && shown) {
    line = menuLine(shown, model.model, words);
  }

  const offer = shown ? OFFERS[shown.state] : undefined;
  const hasOffer = offer !== undefined;
  const hadOfferRef = useRef(false);
  useEffect(() => {
    // The button that was pressed is gone, and the keyboard stays near it.
    if (
      hadOfferRef.current &&
      !hasOffer &&
      document.activeElement === document.body
    ) {
      linkRef.current?.focus();
    }
    hadOfferRef.current = hasOffer;
  }, [hasOffer]);

  return (
    <div className="menu-part">
      <MenuLink
        ref={linkRef}
        link={link}
        line={line}
        trouble={shown?.state === "lost"}
        oneLine={shown?.state === "done"}
      />
      {shown && isUnderWay(shown.state) && (
        <QueueMenuProgress status={shown} queue={queue} offer={offer} />
      )}
      {connected && curateThese && (
        <button
          type="button"
          className="text-link curator-menu-these"
          onClick={curateThese.onOpen}
        >
          {curateThese.label}
        </button>
      )}
    </div>
  );
}
