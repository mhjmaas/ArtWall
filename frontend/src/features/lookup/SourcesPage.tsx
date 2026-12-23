import { useId, useRef } from "react";
import CardFoot from "@/components/CardFoot";
import ChangesNote from "@/components/ChangesNote";
import { usePageKeys } from "@/lib/keyboard";
import LeaveQuestion from "@/components/LeaveQuestion";
import { isPlainLeftClick } from "@/lib/navigation/routing";
import SourceForm from "./SourceForm";
import SourceList from "./SourceList";
import { useKeyboardSpace } from "@/hooks/useKeyboardSpace";
import { useRoomForCardFoot } from "@/hooks/useRoomForCardFoot";
import { useSources } from "./useSources";
import { WallWords } from "@/components/WallMessage";

interface SourcesPageProps {
  /** The way back to where they were opened from. */
  back: { label: string; href: string };
  onClose: () => void;
}

/** The metadata sources, on a stretch of wall above a ledge with the way back. */
export default function SourcesPage({ back, onClose }: SourcesPageProps) {
  const sources = useSources(onClose);
  const { list, form, guard, error, note } = sources;
  const formId = useId();
  const windowRef = useRef<HTMLDivElement>(null);
  const keyboardSpace = useKeyboardSpace(true, windowRef);
  const roomForFoot = useRoomForCardFoot();
  usePageKeys({ Escape: guard.requestLeave });

  const actions = (
    <>
      <p role="status" className="edit-count">
        <ChangesNote count={form.changes}>
          {note ?? "Keys stay on your Artwall server."}
        </ChangesNote>
      </p>
      {list && (
        <button
          type="submit"
          form={formId}
          className="button button-filled max-sm:px-3"
          disabled={form.changes === 0}
          aria-busy={form.saving}
        >
          {form.saving ? "Saving…" : "Save source"}
        </button>
      )}
      {error && (
        <p role="alert" className="detail-notice label-card">
          {error}
        </p>
      )}
      {guard.asking && <LeaveQuestion count={form.changes} guard={guard} />}
    </>
  );

  // As on the wall, the ledge comes first in the page and only looks last.
  return (
    <div className="wall-surface sources-page" style={keyboardSpace}>
      <div ref={windowRef} className="invisible fixed inset-y-0" />
      <header className="detail-header">
        <div className="wall-ledge form-ledge cards-ledge ledge">
          <a
            href={back.href}
            className="button max-sm:px-3"
            aria-disabled={form.saving}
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
              onOpen={sources.open}
              onSwitch={sources.setEnabled}
            />
            <SourceForm
              id={formId}
              form={form}
              onChanged={sources.replace}
              onEscape={guard.requestLeave}
              foot={roomForFoot && <CardFoot aboveLedge>{actions}</CardFoot>}
            />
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
