import { useState, type ReactNode } from "react";
import { usePageKeys } from "@/lib/keyboard";
import { followInPage, type PageLink } from "@/lib/navigation/routing";

/** One part of the setup, which the side shows by its name and a note. */
export interface SetupPanel {
  id: string;
  name: string;
  note: string;
  /** The heading of the panel, and what to know before using it. */
  title: string;
  hint: string;
  content: ReactNode;
}

/** A page of its own that belongs with the setup. */
type SetupLink = PageLink & { note: string };

interface SetupPageProps {
  /** What stands at the side, from top to bottom. */
  entries: (SetupPanel | SetupLink)[];
  /** The panel that shows at the start; without it, the first one. */
  startId?: string;
  /** The way back to the page that it was opened from. */
  back: { label: string; href: string };
  onClose: () => void;
}

/** Artwall setup: its parts at the side, and the one that is open beside them. */
export default function SetupPage({
  entries,
  startId,
  back,
  onClose,
}: SetupPageProps) {
  const panels = entries.filter((entry) => "content" in entry);
  const [openId, setOpenId] = useState(startId ?? panels[0]?.id);
  const panel = panels.find(({ id }) => id === openId) ?? panels[0];
  usePageKeys({ Escape: onClose });

  // As on the wall, the ledge comes first in the page and only looks last.
  return (
    <div className="wall-surface setup-page">
      <header className="detail-header">
        <div className="wall-ledge form-ledge cards-ledge ledge">
          <a
            href={back.href}
            className="button max-sm:px-3"
            onClick={followInPage(onClose)}
          >
            {back.label}
          </a>
          <p role="status" className="edit-count">
            <span className="max-sm:sr-only">
              Changes are saved as you make them.
            </span>
          </p>
        </div>
      </header>
      <main className="setup-main">
        <nav className="setup-nav label-card" aria-label="Artwall setup">
          <h1>Artwall setup</h1>
          <ul>
            {entries.map((entry) =>
              "content" in entry ? (
                <li
                  key={entry.name}
                  data-open={entry.id === panel?.id || undefined}
                >
                  <button
                    type="button"
                    className="setup-pick"
                    aria-current={entry.id === panel?.id ? "page" : undefined}
                    onClick={() => setOpenId(entry.id)}
                  >
                    <b>{entry.name}</b>
                    <span>{entry.note}</span>
                  </button>
                </li>
              ) : (
                <li key={entry.name}>
                  <a
                    href={entry.href}
                    className="setup-pick"
                    onClick={followInPage(entry.onOpen)}
                  >
                    <b>{entry.name}</b>
                    <span>{entry.note}</span>
                  </a>
                </li>
              ),
            )}
          </ul>
        </nav>
        {panel && (
          <section
            className="setup-panel label-card"
            aria-labelledby="setup-panel-heading"
          >
            <h2 id="setup-panel-heading">{panel.title}</h2>
            <p className="setup-hint">{panel.hint}</p>
            {panel.content}
          </section>
        )}
      </main>
    </div>
  );
}
