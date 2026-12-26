import { useEffect } from "react";
import PassingFrames from "./PassingFrames";
import {
  isFiltered,
  isScanning,
  scanProgress,
  type FilterState,
  type WallState,
} from "@/lib/wallState";

interface WallMessageProps {
  state: WallState;
  filters: FilterState;
  onAddPicture: () => void;
  onRescan: () => void;
  onReload: () => void;
  onClearFilters: () => void;
}

interface Message {
  title: string;
  text?: string;
  /** Under the text, and changing while one looks at it. */
  detail?: string;
  action?: { label: string; run: () => void };
  /** Beside the action, which is then the main button. */
  link?: { label: string; run: () => void };
  role?: "alert" | "status";
  /** Appears only when the wait is long enough to notice. */
  delayed?: boolean;
  /** Frames pass behind the words, because the wait is long. */
  passing?: boolean;
}

const UNREACHABLE = "Artwall cannot be reached";
const LOADING: Message = { title: "Loading artwork…", delayed: true };

/** Choose the words for a wall without artwork. */
function emptyWallMessage({
  state,
  filters,
  onAddPicture,
  onRescan,
  onReload,
  onClearFilters,
}: WallMessageProps): Message {
  if (state.disconnected) {
    return {
      title: UNREACHABLE,
      text: "Check that it is running and that this device is on your network. The wall comes back by itself.",
      action: { label: "Try again", run: onReload },
      role: "alert",
      delayed: true,
    };
  }
  if (state.loadError) {
    return {
      title: "The wall could not be loaded",
      text: state.loadError,
      action: { label: "Try again", run: onReload },
      role: "alert",
    };
  }
  if (isFiltered(filters)) {
    return state.loading
      ? LOADING
      : {
          title: "Nothing here matches all of that",
          text: "Remove a filter, or try fewer words. Every filter you add narrows the wall.",
          action: { label: "Clear search and filters", run: onClearFilters },
        };
  }
  if (isScanning(state)) {
    return {
      title: "Hanging your art",
      text: "Artwall is looking through your art folder. The first time can take a while.",
      detail: scanProgress(state),
      passing: true,
    };
  }
  if (state.changing) {
    return {
      title: "Your art is arriving",
      text: "It hangs here once the changes in your art folder are complete.",
    };
  }
  if (state.scanError) {
    return {
      title: "Your art could not be scanned",
      text: state.scanError,
      action: { label: "Rescan art", run: onRescan },
      role: "alert",
    };
  }
  return state.loading
    ? LOADING
    : {
        title: "This wall is still empty",
        text: "Add your first picture here, or copy art into your art folder. Artwall notices that by itself.",
        action: { label: "Add a picture", run: onAddPicture },
        link: { label: "Rescan art", run: onRescan },
      };
}

interface WallWordsProps extends Omit<Message, "passing"> {
  heading?: "h1" | "h2";
}

/** Words painted on the wall. */
export function WallWords({
  heading: Heading = "h2",
  role,
  title,
  text,
  detail,
  action,
  link,
  delayed,
}: WallWordsProps) {
  return (
    <div
      className={`wall-message ${delayed ? "appears-delayed" : "appears-after-art"}`}
      role={role}
    >
      <Heading className="wall-lettering text-[clamp(2.5rem,3.6vw,3.25rem)] leading-[1.04]">
        {title}
      </Heading>
      {text && (
        <p className="m-0 text-[1.1875rem] font-semibold text-(--surface-soft)">
          {text}
        </p>
      )}
      {detail && <p className="m-0 tabular-nums">{detail}</p>}
      {action && (
        <div className="flex flex-wrap items-center gap-x-[22px] gap-y-2">
          <button
            type="button"
            className={`button ${link ? "button-filled" : ""}`}
            onClick={action.run}
          >
            {action.label}
          </button>
          {link && (
            <button type="button" className="text-link" onClick={link.run}>
              {link.label}
            </button>
          )}
        </div>
      )}
    </div>
  );
}

/** Words for a wall where no artwork hangs. */
export function EmptyWallMessage(props: WallMessageProps) {
  const { passing, ...message } = emptyWallMessage(props);
  return (
    <>
      {passing && <PassingFrames />}
      <WallWords key={message.title} {...message} />
    </>
  );
}

/** A small label about an error, with a way to try again. */
export function ErrorNotice({
  className,
  error,
  retry,
}: {
  className: string;
  error: string;
  retry: { label: string; run: () => void };
}) {
  return (
    <div className={`${className} label-card appears`} role="alert">
      <p className="m-0">{error}</p>
      <button type="button" className="text-link" onClick={retry.run}>
        {retry.label}
      </button>
    </div>
  );
}

const PASSING_MS = 12_000;

/** A small label about something that happened, which goes away by itself. */
export function PassingNotice({
  text,
  onPassed,
}: {
  text: string;
  onPassed: () => void;
}) {
  useEffect(() => {
    const timer = window.setTimeout(onPassed, PASSING_MS);
    return () => window.clearTimeout(timer);
  }, [text, onPassed]);
  // An alert, because the user may not expect it.
  return (
    <p className="wall-notice label-card appears" role="alert">
      {text}
    </p>
  );
}

/** A small label by the ledge for scans and errors while artwork hangs. */
export function WallNotice({
  state,
  onRescan,
  onReload,
}: Pick<WallMessageProps, "state" | "onRescan" | "onReload">) {
  const error = state.disconnected
    ? `${UNREACHABLE}.`
    : state.loadError;
  const reload = { label: "Try again", run: onReload };

  if (!state.disconnected && isScanning(state)) {
    return <p className="wall-notice label-card appears">{state.scanStatus}</p>;
  }
  if (error) {
    return <ErrorNotice className="wall-notice" error={error} retry={reload} />;
  }
  if (state.changing) {
    return <p className="wall-notice label-card appears">{state.scanStatus}</p>;
  }
  return state.scanError ? (
    <ErrorNotice
      className="wall-notice"
      error={state.scanError}
      retry={{ label: "Rescan art", run: onRescan }}
    />
  ) : null;
}
