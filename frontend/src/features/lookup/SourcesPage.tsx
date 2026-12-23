import { useId, useRef, useState } from "react";
import CardFoot from "@/components/CardFoot";
import ChangesNote from "@/components/ChangesNote";
import { usePageKeys } from "@/lib/keyboard";
import LeaveQuestion from "@/components/LeaveQuestion";
import { isPlainLeftClick } from "@/lib/navigation/routing";
import SourceForm from "./SourceForm";
import SourceList from "./SourceList";
import type { Source } from "@/features/lookup/sources/api";
import { useKeyboardSpace } from "@/hooks/useKeyboardSpace";
import { useRoomForCardFoot } from "@/hooks/useRoomForCardFoot";
import { useSources } from "@/features/lookup/sources/hooks/useSources";
import { useWebSearch } from "./web/useWebSearch";
import { WallWords } from "@/components/WallMessage";
import WebSearchForm from "./web/WebSearchForm";

interface SourcesPageProps {
  /** The way back to where they were opened from. */
  back: { label: string; href: string };
  onClose: () => void;
}

/** The metadata sources, on a stretch of wall above a ledge with the way back. */
export default function SourcesPage({ back, onClose }: SourcesPageProps) {
  const webSearch = useWebSearch();
  const { web, limits } = webSearch;
  const sources = useSources(onClose, limits);
  const { list, form, guard } = sources;
  const [webOpen, setWebOpen] = useState(false);
  const [webOpened, setWebOpened] = useState(0);
  const [webStops, setWebStops] = useState(0);
  const [webNote, setWebNote] = useState<string | null>(null);
  const isTavily = webSearch.connection.engine === "tavily";
  const formId = useId();
  const windowRef = useRef<HTMLDivElement>(null);
  const keyboardSpace = useKeyboardSpace(true, windowRef);
  const roomForFoot = useRoomForCardFoot();
  usePageKeys({ Escape: guard.requestLeave });

  const openSource = (source: Source | null) =>
    sources.open(source, () => setWebOpen(false));
  const openWeb = () =>
    sources.instead(() => {
      setWebOpen(true);
      setWebNote(null);
      setWebOpened((count) => count + 1);
    });
  const saveWeb = () =>
    void limits.save().then((saved) => {
      if (saved) {
        setWebNote("Web search saved.");
      } else {
        setWebStops((count) => count + 1);
      }
    });

  // Only what is in the form can have changes.
  const changes = webOpen ? limits.changes : form.changes;
  const saving = webOpen ? limits.saving : form.saving;
  const error = sources.error ?? webSearch.error;
  const note = webOpen
    ? (webNote ??
      (isTavily
        ? "Your key stays on your Artwall server."
        : "Only the Curator uses it."))
    : (sources.note ?? "Keys stay on your Artwall server.");

  const actions = (
    <>
      <p role="status" className="edit-count">
        <ChangesNote count={changes}>{note}</ChangesNote>
      </p>
      {list && (
        <button
          type="submit"
          form={formId}
          className="button button-filled max-sm:px-3"
          disabled={changes === 0}
          aria-busy={saving}
        >
          {saving ? "Saving…" : webOpen ? "Save web search" : "Save source"}
        </button>
      )}
      {error && (
        <p role="alert" className="detail-notice label-card">
          {error}
        </p>
      )}
      {guard.asking && <LeaveQuestion count={changes} guard={guard} />}
    </>
  );

  const foot = roomForFoot && <CardFoot aboveLedge>{actions}</CardFoot>;

  // As on the wall, the ledge comes first in the page and only looks last.
  return (
    <div className="wall-surface sources-page" style={keyboardSpace}>
      <div ref={windowRef} className="invisible fixed inset-y-0" />
      <header className="detail-header">
        <div className="wall-ledge form-ledge cards-ledge ledge">
          <a
            href={back.href}
            className="button max-sm:px-3"
            aria-disabled={saving}
            onClick={(event) => {
              if (isPlainLeftClick(event)) {
                event.preventDefault();
                guard.requestLeave();
              }
            }}
          >
            {back.label}
          </a>
          {!roomForFoot && actions}
        </div>
      </header>
      <main className="sources-main">
        {list ? (
          <>
            <SourceList
              sources={list}
              openId={form.source?.id ?? null}
              onOpen={openSource}
              onSwitch={sources.setEnabled}
              web={web}
              webProblem={webSearch.loadError}
              webOpen={webOpen}
              onOpenWeb={openWeb}
              onSwitchWeb={(enabled) => {
                // Without a key or an address, there is something to do first.
                if (!webSearch.setEnabled(enabled)) {
                  openWeb();
                }
              }}
            />
            {webOpen && web ? (
              <WebSearchForm
                id={formId}
                web={web}
                state={webSearch}
                opened={webOpened}
                stops={webStops}
                onChoose={(engine) =>
                  sources.instead(() => webSearch.connection.choose(engine))
                }
                onSave={saveWeb}
                onEscape={guard.requestLeave}
                foot={foot}
              />
            ) : (
              <SourceForm
                id={formId}
                form={form}
                onChanged={sources.replace}
                onEscape={guard.requestLeave}
                foot={foot}
              />
            )}
          </>
        ) : sources.loadError ? (
          <WallWords
            heading="h1"
            role="alert"
            title="The sources could not be loaded"
            text={sources.loadError}
            action={{ label: "Try again", run: sources.reload }}
          />
        ) : (
          <WallWords
            heading="h1"
            role="status"
            title="Loading sources…"
            delayed
          />
        )}
      </main>
    </div>
  );
}
