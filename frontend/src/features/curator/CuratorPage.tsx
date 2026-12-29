import { useRef } from "react";
import Logo from "@/components/Logo";
import { WallWords } from "@/components/WallMessage";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { usePageKeys } from "@/lib/keyboard";
import { followInPage } from "@/lib/navigation/routing";
import { reasonOf } from "@/lib/requestErrors";
import { messages, type QueueWords } from "./language/queue/messages";
import { useItemsGlide } from "./motion/useItemsGlide";
import { useSteadyStatus } from "./motion/useSteadyStatus";
import NowCurating from "./NowCurating";
import QueueProgress from "./QueueProgress";
import type { QueueLinks } from "./queueLinks";
import type { QueueAction, QueueState } from "./queueApi";
import { useQueue } from "./useQueue";
import { useStoredModel } from "./useStoredModel";

interface CuratorPageProps {
  /** The way back to the wall. */
  back: { label: string; href: string };
  onClose: () => void;
  /** Open the settings of the Curator's model. */
  onOpenModel: () => void;
  /** Ask what the Curator is to curate again in all art, on the wall. */
  onCurateAgain: () => void;
  links: QueueLinks;
}

/** The button at the end of the ledge, for each state. */
const ACTIONS: Partial<
  Record<
    QueueState,
    { label: keyof QueueWords["actions"]; action: QueueAction }
  >
> = {
  "not-started": { label: "start", action: "start" },
  working: { label: "pause", action: "pause" },
  pausing: { label: "continue", action: "continue" },
  paused: { label: "continue", action: "continue" },
  lost: { label: "tryAgainNow", action: "try-again" },
};

function footText(state: QueueState, { page }: QueueWords): string {
  if (state === "done") {
    return page.newArt;
  }
  return state === "not-started" || state === "no-model"
    ? ""
    : page.meanwhile;
}

/**
 * The Curator's page: what it looks at now and how far it is, with a way to start,
 * pause, and go on. Without a model, it offers to connect one.
 */
export default function CuratorPage({
  back,
  onClose,
  onOpenModel,
  onCurateAgain,
  links,
}: CuratorPageProps) {
  const shared = useMessages(sharedMessages);
  const words = useMessages(messages);
  const { page } = words;
  const { model, error } = useStoredModel();
  const queue = useQueue();
  const status = useSteadyStatus(queue.status);
  const pageRef = useRef<HTMLDivElement>(null);
  // Where the works stand below how far it is, they make room for it.
  useItemsGlide(pageRef, { duration: "--duration-part" });
  usePageKeys({ Escape: onClose });
  // The model is read once, and the queue tells when it is gone since.
  const noModel =
    model !== null && (!model.connected || status?.state === "no-model");
  const order = status?.translating?.is_order ? status.translating : null;
  const shown = noModel || status?.state === "no-model" ? null : status;
  const action = shown && ACTIONS[shown.state];

  // As on the wall, the ledge comes first in the page and only looks last.
  return (
    <div className="wall-surface curator-page">
      <Logo place="corner" className="logo-beside-cards" />
      <header className="detail-header">
        <div className="wall-ledge form-ledge ledge">
          <Logo className="logo-off-corner" />
          <a
            href={back.href}
            className="button max-sm:px-3"
            onClick={followInPage(onClose)}
          >
            {back.label}
          </a>
          <p className="queue-foot max-sm:sr-only" role="status">
            {queue.problem ?? (shown ? footText(shown.state, words) : "")}
          </p>
          {shown && (
            <button
              type="button"
              className="button max-sm:hidden"
              onClick={onOpenModel}
            >
              {page.model}
            </button>
          )}
          {shown?.state === "done" && (
            <button
              type="button"
              className="button button-filled ml-auto max-sm:px-3"
              onClick={onCurateAgain}
            >
              {page.curateAgain}
            </button>
          )}
          {action && (
            <button
              type="button"
              className="button button-filled ml-auto max-sm:px-3"
              aria-busy={queue.asking}
              onClick={() => queue.ask(action.action)}
            >
              {words.actions[action.label]}
            </button>
          )}
        </div>
      </header>
      <main className="curator-main">
        {error && (
          <WallWords
            heading="h1"
            role="alert"
            title={page.notLoaded}
            text={reasonOf(error, shared)}
          />
        )}
        {noModel && (
          <WallWords
            heading="h1"
            title={
              order
                ? words.translating.noModel.title
                : page.noModel.title
            }
            text={
              order
                ? words.translating.noModel.text(
                    order.language,
                    status?.counts.waiting ?? 0,
                    status?.leads === "translating",
                  )
                : page.noModel.text
            }
            action={{ label: page.noModel.connect, run: onOpenModel }}
          />
        )}
        {shown && (
          <div ref={pageRef} className="queue-page">
            <NowCurating status={shown} />
            <QueueProgress
              status={shown}
              links={links}
              onCurateAgain={onCurateAgain}
              onStart={() => queue.ask("start")}
            />
          </div>
        )}
      </main>
    </div>
  );
}
