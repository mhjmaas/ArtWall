import { useEffect, useId, useRef, type CSSProperties, type Ref } from "react";
import { useMessages } from "@/hooks/useMessages";
import type { ToldCode } from "@/lib/language/codes/list";
import { sharedMessages } from "@/lib/language/messages";
import SendButton from "./SendButton";
import type { Sender } from "./api";
import { matName } from "./matName";
import { messages } from "./messages";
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
  const { panel, matTypes, matColors } = useMessages(messages);
  const { matType, matColor, pending, chooseType, chooseColor } = sending;
  const id = useId();
  const unnamed = sender.mat_colors.length > NAMED_COLORS;
  return (
    <>
      <fieldset className="swatches" disabled={pending}>
        <legend>{panel.mat}</legend>
        <Swatch
          group={`${id}-mat`}
          label={panel.noMat}
          checked={!matType}
          onChoose={() => chooseType(null)}
          className="swatch-picture"
        />
        {sender.mat_types.map(({ id: typeId, name, width_percent: width }) => (
          <Swatch
            key={typeId}
            group={`${id}-mat`}
            label={matName({ id: typeId, name }, matTypes)}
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
          {panel.mayDiffer}
        </p>
      )}
      {sender.mat_types.length > 0 && (
        <fieldset
          className={`swatches ${unnamed ? "swatches-unnamed" : ""}`}
          disabled={pending}
        >
          <legend>
            {panel.color}
            {unnamed && matType && matColor && (
              <span aria-hidden="true">{matName(matColor, matColors)}</span>
            )}
          </legend>
          {sender.mat_colors.map(({ id: colorId, name, value }) => (
            <Swatch
              key={colorId}
              group={`${id}-color`}
              label={matName({ id: colorId, name }, matColors)}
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
  const { forms } = useMessages(sharedMessages);
  return (
    <button type="button" className="button" onClick={sending.cancel}>
      {forms.cancel}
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
  const shared = useMessages(sharedMessages);
  const { panel } = useMessages(messages);
  const { frame, sender, pending, sendProblem, send } = sending;
  if (!frame) {
    return (
      <SendButton dot={false} onPress={onSetUp}>
        {panel.connect}
      </SendButton>
    );
  }
  return (
    <SendButton busy={pending} unavailable={!sender} onPress={send}>
      {pending
        ? panel.sending
        : sendProblem
          ? shared.tryAgain
          : panel.sendNow}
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
const SETUP_WAYS: Partial<
  Record<ToldCode["code"], "checkAddress" | "connectAgain">
> = {
  "frame-silent": "checkAddress",
  "other-tv-at-address": "checkAddress",
  "frame-forgot-artwall": "connectAgain",
};

/** Why the artwork was not sent. The mat is kept. */
function SendProblem({ sending, onSetUp }: SendActionProps) {
  const { panel } = useMessages(messages);
  const { sendProblem: problem } = sending;
  const boxRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (problem) {
      boxRef.current?.scrollIntoView({ block: "nearest" });
    }
  }, [problem]);
  const way = problem?.code && SETUP_WAYS[problem.code];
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
              {panel[way]}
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
  const shared = useMessages(sharedMessages);
  const { panel } = useMessages(messages);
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
          {frame ? panel.title(frame.name) : panel.titleWithoutFrame}
        </h1>
        <p className="mb-0 mt-1.5 text-(--surface-soft)">
          {panel.hint}
        </p>
        {!frame && sender && (
          <p className="send-unconnected">
            <b>{panel.noFrame}</b>
            {panel.noFrameHint}
          </p>
        )}
        {frame && matsNote === "none" && (
          <p role="status" className="send-note">
            {panel.noMats}
          </p>
        )}
        {frame && matsNote === "unknown" && (
          <p role="status" className="send-note">
            {panel.matsUnknown}
          </p>
        )}
        {sender && <MatChoices sender={sender} sending={sending} />}
        {!sender && !error && (
          <p role="status" className="appears-delayed mb-0 mt-4.5">
            {panel.loadingMats}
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
              {shared.tryAgain}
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
