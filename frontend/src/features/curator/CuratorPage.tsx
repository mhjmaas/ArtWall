import { useRef } from "react";
import Logo from "@/components/Logo";
import { WallWords } from "@/components/WallMessage";
import { usePageKeys } from "@/lib/keyboard";
import { followInPage } from "@/lib/navigation/routing";
import { useItemsGlide } from "./motion/useItemsGlide";
import { useSteadyStatus } from "./motion/useSteadyStatus";
import NowCurating from "./NowCurating";
import QueueProgress, { type QueueLinks } from "./QueueProgress";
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
  Record<QueueState, { label: string; action: QueueAction }>
> = {
  "not-started": { label: "Start curating", action: "start" },
  working: { label: "Pause", action: "pause" },
  pausing: { label: "Continue", action: "continue" },
  paused: { label: "Continue", action: "continue" },
  lost: { label: "Try again now", action: "try-again" },
};

function footText(state: QueueState): string {
  if (state === "done") {
    return "New art is curated when it is added.";
  }
  return state === "not-started" || state === "no-model"
    ? ""
    : "You can use the wall meanwhile.";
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
  const { model, error } = useStoredModel();
  const queue = useQueue();
  const status = useSteadyStatus(queue.status);
  const pageRef = useRef<HTMLDivElement>(null);
  // Where the works stand below how far it is, they make room for it.
  useItemsGlide(pageRef, { duration: "--duration-part" });
  usePageKeys({ Escape: onClose });
  const noModel = model !== null && !model.connected;
  const shown =
    !noModel && status && status.state !== "no-model" ? status : null;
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
            {queue.problem ?? (shown ? footText(shown.state) : "")}
          </p>
          {shown && (
            <button
              type="button"
              className="button max-sm:hidden"
              onClick={onOpenModel}
            >
              Curator’s model
            </button>
          )}
          {shown?.state === "done" && (
            <button
              type="button"
              className="button button-filled ml-auto max-sm:px-3"
              onClick={onCurateAgain}
            >
              Curate again
            </button>
          )}
          {action && (
            <button
              type="button"
              className="button button-filled ml-auto max-sm:px-3"
              aria-busy={queue.asking}
              onClick={() => queue.ask(action.action)}
            >
              {action.label}
            </button>
          )}
        </div>
      </header>
      <main className="curator-main">
        {error && (
          <WallWords
            heading="h1"
            role="alert"
            title="The Curator could not be loaded"
            text={error}
          />
        )}
        {noModel && (
          <WallWords
            heading="h1"
            title="The Curator has no model yet"
            text="Everything else in Artwall works without it. Connect a model, and the Curator names your art, finds its style and sorts it into your collections."
            action={{ label: "Connect a model", run: onOpenModel }}
          />
        )}
        {shown && (
          <div ref={pageRef} className="queue-page">
            <NowCurating status={shown} />
            <QueueProgress
              status={shown}
              links={links}
              onCurateAgain={onCurateAgain}
            />
          </div>
        )}
      </main>
    </div>
  );
}
