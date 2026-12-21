import { WallWords } from "@/components/WallMessage";
import { usePageKeys } from "@/lib/keyboard";
import { followInPage } from "@/lib/navigation/routing";
import { useStoredModel } from "./useStoredModel";

interface CuratorPageProps {
  /** The way back to the wall. */
  back: { label: string; href: string };
  onClose: () => void;
  /** Open the settings of the Curator's model. */
  onOpenModel: () => void;
}

/** The Curator's page. Without a model, it offers to connect one. */
export default function CuratorPage({
  back,
  onClose,
  onOpenModel,
}: CuratorPageProps) {
  const { model, error } = useStoredModel();
  usePageKeys({ Escape: onClose });

  // As on the wall, the ledge comes first in the page and only looks last.
  return (
    <div className="wall-surface curator-page">
      <header className="detail-header">
        <div className="wall-ledge form-ledge ledge">
          <a
            href={back.href}
            className="button max-sm:px-3"
            onClick={followInPage(onClose)}
          >
            {back.label}
          </a>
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
        {model && !model.connected && (
          <WallWords
            heading="h1"
            title="The Curator has no model yet"
            text="Everything else in Artwall works without it. Connect a model, and the Curator names your art, finds its style and sorts it into your collections."
            action={{ label: "Connect a model", run: onOpenModel }}
          />
        )}
        {model?.connected && (
          <WallWords
            heading="h1"
            title={`The Curator works with ${model.model}`}
            text={
              model.use_anyway
                ? "You chose this model although its test found that it misses something."
                : "It is the model that does all of the Curator’s work."
            }
            action={{ label: "Curator’s model", run: onOpenModel }}
          />
        )}
      </main>
    </div>
  );
}
