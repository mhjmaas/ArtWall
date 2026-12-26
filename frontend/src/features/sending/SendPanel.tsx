import { useEffect, useId, useRef, type CSSProperties, type Ref } from "react";
import SendButton from "./SendButton";
import type { Sender } from "./api";
import { UNKNOWN_WIDTH, type Sending } from "./useSending";

/** With more colors than this, their names would not fit any more. */
const NAMED_COLORS = 8;

// The mat looks wider on a swatch than it is, so that the small pictures differ.
const SWATCH_MAT_SCALE = 1.6;

interface SwatchStyle extends CSSProperties {
  "--swatch-color"?: string;
  "--swatch-mat"?: string;
}

interface SwatchProps {
  /** The radio group it is in. */
  group: string;
  label: string;
  checked: boolean;
  onChoose: () => void;
  /** The name only shows while pointing at it, and to a screen reader. */
  unnamed?: boolean;
  className?: string;
  style?: SwatchStyle;
}

function Swatch({
  group,
  label,
  checked,
  onChoose,
  unnamed = false,
  className = "",
  style,
}: SwatchProps) {
  return (
    <label className="swatch" title={unnamed ? label : undefined}>
      <input
        type="radio"
        name={group}
        checked={checked}
        onChange={onChoose}
      />
      <span className={`swatch-sample ${className}`} style={style} />
      <span className={unnamed ? "sr-only" : ""}>{label}</span>
    </label>
  );
}

function MatChoices({ sender, sending }: { sender: Sender; sending: Sending }) {
  const { matType, matColor, pending, chooseType, chooseColor } = sending;
  const id = useId();
  const unnamed = sender.mat_colors.length > NAMED_COLORS;
  return (
    <>
      <fieldset className="swatches" disabled={pending}>
        <legend>Mat</legend>
        <Swatch
          group={`${id}-mat`}
          label="None"
          checked={!matType}
          onChoose={() => chooseType(null)}
          className="swatch-picture"
        />
        {sender.mat_types.map(({ id: typeId, name, width_percent: width }) => (
          <Swatch
            key={typeId}
            group={`${id}-mat`}
            label={name}
            checked={matType?.id === typeId}
            onChoose={() => chooseType(typeId)}
            className="swatch-picture"
            style={{
              "--swatch-color": matColor?.value,
              "--swatch-mat": `${(width ?? UNKNOWN_WIDTH) * SWATCH_MAT_SCALE}%`,
            }}
          />
        ))}
      </fieldset>
      {matType?.width_percent === null && (
        <p className="send-note" role="status">
          This mat may look different on the TV.
        </p>
      )}
      {sender.mat_types.length > 0 && (
        <fieldset
          className={`swatches ${unnamed ? "swatches-unnamed" : ""}`}
          disabled={pending}
        >
          <legend>
            Color
            {unnamed && matType && matColor && (
              <span aria-hidden="true">{matColor.name}</span>
            )}
          </legend>
          {sender.mat_colors.map(({ id: colorId, name, value }) => (
            <Swatch
              key={colorId}
              group={`${id}-color`}
              label={name}
              unnamed={unnamed}
              checked={matType !== undefined && matColor?.id === colorId}
              onChoose={() => chooseColor(colorId)}
              style={{ "--swatch-color": value }}
            />
          ))}
        </fieldset>
      )}
    </>
  );
}

function CancelButton({ sending }: { sending: Sending }) {
  return (
    <button type="button" className="button" onClick={sending.cancel}>
      Cancel
    </button>
  );
}

interface SendActionProps {
  sending: Sending;
  /** Go to the Frames in Settings, and then come back here. */
  onSetUp: () => void;
}

/** Sends the artwork as it is shown, or leads to connecting a Frame first. */
function SendNowButton({ sending, onSetUp }: SendActionProps) {
  const { frame, sender, pending, sendProblem, send } = sending;
  if (!frame) {
    return (
      <SendButton dot={false} onPress={onSetUp}>
        Connect your Frame
      </SendButton>
    );
  }
  return (
    <SendButton busy={pending} unavailable={!sender} onPress={send}>
      {pending ? "Sending…" : sendProblem ? "Try again" : "Send now"}
    </SendButton>
  );
}

/** The panel's buttons on the ledge, while the panel hangs below the artwork. */
export function SendLedge(props: SendActionProps) {
  return (
    <>
      <CancelButton sending={props.sending} />
      <SendNowButton {...props} />
    </>
  );
}

/** What can be done about a problem at the Frames in Settings. */
const SETUP_WAYS: Partial<Record<string, string>> = {
  silent: "Check its address",
  "other-tv": "Check its address",
  forgotten: "Connect it again",
};

/** Why the artwork was not sent. The mat is kept. */
function SendProblem({ sending, onSetUp }: SendActionProps) {
  const { sendProblem: problem } = sending;
  const boxRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (problem) {
      boxRef.current?.scrollIntoView({ block: "nearest" });
    }
  }, [problem]);
  const way = problem && SETUP_WAYS[problem.kind];
  return (
    problem && (
      <div ref={boxRef} role="alert" className="connection-box" data-trouble>
        <span className="connection-bang" aria-hidden="true">
          !
        </span>
        <div className="connection-words">
          <b>{problem.title}</b> <small>{problem.advice}</small>
          {way && (
            <button type="button" className="text-link" onClick={onSetUp}>
              {way}
            </button>
          )}
        </div>
      </div>
    )
  );
}

/** Takes the label's place to choose a mat, which the artwork shows at once. */
export default function SendPanel({
  sending,
  onSetUp,
  ref,
}: SendActionProps & { ref?: Ref<HTMLElement> }) {
  const headingId = useId();
  const { frame, sender, error, retry, cancel, matsNote } = sending;
  return (
    <section
      ref={ref}
      className="send-panel label-card outline-none"
      aria-labelledby={headingId}
      tabIndex={-1}
      onKeyDown={(event) => {
        // The page leaves the keys alone in a field, and a swatch is one.
        if (event.key === "Escape") {
          event.preventDefault();
          cancel();
        }
      }}
    >
      <div className="send-choices">
        <h1
          id={headingId}
          className="m-0 text-[1.6875rem] font-bold leading-[1.12] tracking-[-0.015em] text-balance"
        >
          {frame ? `Send to the ${frame.name}` : "Send to Frame"}
        </h1>
        <p className="mb-0 mt-1.5 text-(--surface-soft)">
          The picture shows how it will look.
        </p>
        {!frame && sender && (
          <p className="send-unconnected">
            <b>No Frame is connected yet</b>
            You can already see how a mat looks.
          </p>
        )}
        {frame && matsNote === "none" && (
          <p role="status" className="send-note">
            This Frame offers no mats, so the rest of its screen stays black.
          </p>
        )}
        {frame && matsNote === "unknown" && (
          <p role="status" className="send-note">
            This Frame has not told its mats yet, so the work starts without one.
          </p>
        )}
        {sender && <MatChoices sender={sender} sending={sending} />}
        {!sender && !error && (
          <p role="status" className="appears-delayed mb-0 mt-4.5">
            Loading the mats…
          </p>
        )}
        {error && (
          <div role="alert" className="mt-4">
            <p className="m-0">{error}</p>
            <button
              type="button"
              className="text-link"
              onClick={(event) => {
                // This button goes away, so the focus moves to what it is about.
                event.currentTarget.closest("section")?.focus();
                retry();
              }}
            >
              Try again
            </button>
          </div>
        )}
        <SendProblem sending={sending} onSetUp={onSetUp} />
      </div>
      <div className="send-panel-actions">
        <CancelButton sending={sending} />
        <SendNowButton sending={sending} onSetUp={onSetUp} />
      </div>
    </section>
  );
}
