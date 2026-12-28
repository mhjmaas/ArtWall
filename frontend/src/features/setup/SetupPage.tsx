import { useLayoutEffect, useRef } from "react";
import CardFoot from "@/components/CardFoot";
import LeaveQuestion from "@/components/LeaveQuestion";
import Logo from "@/components/Logo";
import { useKeyboardSpace } from "@/hooks/useKeyboardSpace";
import { useMediaQuery } from "@/hooks/useMediaQuery";
import { useMessages } from "@/hooks/useMessages";
import { useRoomForCardFoot } from "@/hooks/useRoomForCardFoot";
import { usePageKeys } from "@/lib/keyboard";
import { sharedMessages } from "@/lib/language/messages";
import { followInPage } from "@/lib/navigation/routing";
import {
  SETUP_START,
  type SetupPlace,
  type SetupWays,
} from "@/lib/navigation/setupPlace";
import { messages } from "./messages";
import type { SetupPart } from "./parts";
import SetupCard from "./SetupCard";
import SetupMenu from "./SetupMenu";
import { useTravel } from "./useTravel";
import { useOpenedFocus } from "./useOpenedFocus";
import { useWaysOut } from "./useWaysOut";
import WorkActions from "./WorkActions";

/** As in setup.css, where a part moves beside the menu. */
const BESIDE = "(width >= 64rem)";
/** The controls that lead a level up and out of Settings. Each part has its own ID. */
const UP = "way-up";
const OUT = "way-out";

interface SetupPageProps {
  /** From top to bottom in the menu. */
  parts: [SetupPart, ...SetupPart[]];
  place: SetupPlace;
  /** The ways to other places in Settings. */
  ways: SetupWays;
  /** The user came here, and did not load the page here. */
  arrived: boolean;
  /** The way back to the page that Settings was opened from. */
  back: { label: string; href: string };
  onClose: () => void;
}

/**
 * Settings: a menu of its parts, and the one that is open, which can have a level
 * deeper in it. They are beside each other where the window has room, and otherwise
 * one level shows at a time. The ledge leads out of Settings, and the top of the card
 * one level up.
 */
export default function SetupPage({
  parts,
  place,
  ways,
  arrived,
  back,
  onClose,
}: SetupPageProps) {
  const { forms } = useMessages(sharedMessages);
  const words = useMessages(messages);
  const wide = useMediaQuery(BESIDE);
  const part =
    parts.find(({ id }) => id === place.part) ?? (wide ? parts[0] : null);
  const level = part?.level;
  const travel = useTravel(
    { wide, part: part?.id ?? null, level: level?.id ?? null },
    parts.map(({ id }) => id),
  );
  const shown = [part?.id, level?.id].filter(Boolean).join(" ");

  useLayoutEffect(() => {
    // So that a window that becomes narrower keeps what it shows.
    if (wide && part && part.id !== place.part) {
      ways.instead({ part: part.id, level: null });
    }
  }, [wide, part?.id, place.part]);

  const isMissing = part?.id === place.part && !level && place.level !== null;
  useLayoutEffect(() => {
    // Such as a source that was removed, which Forward leads to. The entry before it is
    // the part already.
    if (part && isMissing) {
      ways.up({ part: part.id, level: null });
    }
  }, [isMissing]);

  const work = level?.work;
  const { guard, unsaved, leave, busy, stays } = useWaysOut(level, onClose);
  const goUp = !part
    ? null
    : level
      ? () => leave(UP, () => ways.up({ part: part.id, level: null }))
      : wide
        ? null
        : () => ways.up(SETUP_START);
  const goOut = () => leave(OUT, onClose);
  usePageKeys({ Escape: goUp ?? goOut });

  const open = (id: string) => {
    const next = { part: id, level: null };
    if (!wide) {
      ways.deeper(next);
    } else if (id !== part?.id) {
      leave(id, () => ways.instead(next));
    } else if (level) {
      leave(id, () => ways.up(next));
    }
  };

  const pageRef = useRef<HTMLElement>(null);
  const titleRef = useRef<HTMLHeadingElement>(null);
  useOpenedFocus({
    pageRef,
    titleRef,
    travel,
    shown,
    arrived,
    startsInField: level?.startsInField ?? false,
    working: work !== undefined,
    stays,
  });

  const windowRef = useRef<HTMLDivElement>(null);
  const keyboardSpace = useKeyboardSpace(true, windowRef);
  const roomForFoot = useRoomForCardFoot();
  const actions = work && goUp && (
    <WorkActions work={work} onUp={goUp} />
  );
  // Over the foot, where there is one.
  const question = guard.asking && (
    <LeaveQuestion count={unsaved} guard={guard} />
  );
  const onLedge = actions && !roomForFoot;
  const inFoot = actions && roomForFoot;

  // As on the wall, the ledge comes first in the page and only looks last.
  return (
    <div
      className="wall-surface setup-page"
      style={keyboardSpace}
      data-keyboard={keyboardSpace !== undefined || undefined}
    >
      <div ref={windowRef} className="invisible fixed inset-y-0" />
      <Logo place="corner" className="logo-beside-cards" />
      <header className="detail-header">
        <div className="wall-ledge form-ledge cards-ledge ledge">
          <Logo className="logo-off-corner" />
          <a
            href={back.href}
            // Phones have no room for the way out beside what finishes the work.
            className={`button max-sm:px-3 ${onLedge ? "max-sm:hidden" : ""}`}
            aria-disabled={work?.saving}
            aria-busy={busy === OUT}
            onClick={followInPage(goOut)}
          >
            {back.label}
          </a>
          {onLedge ? (
            actions
          ) : (
            <p role="status" className="edit-count">
              {guard.waiting
                ? forms.saving
                : !work &&
                  (part?.told ?? (
                    <span className="max-sm:sr-only">{words.savedAsMade}</span>
                  ))}
            </p>
          )}
          {!inFoot && question}
        </div>
      </header>
      <main ref={pageRef} className="setup-main">
        {(wide || !part) && (
          <SetupMenu
            parts={parts}
            openId={part?.id ?? null}
            from={part ? null : travel.from}
            busyId={busy}
            titleRef={part ? null : titleRef}
            onOpen={open}
          />
        )}
        {part && (
          <SetupCard
            part={part}
            shown={shown}
            from={travel.from}
            beside={wide}
            up={
              goUp && {
                name: level?.up ?? words.name,
                busy: busy === UP,
                go: goUp,
              }
            }
            titleRef={titleRef}
            foot={
              inFoot && (
                <CardFoot>
                  {actions}
                  {question}
                </CardFoot>
              )
            }
          />
        )}
      </main>
    </div>
  );
}
