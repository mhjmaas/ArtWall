import { useRef, type ReactNode, type Ref } from "react";
import { ChevronIcon } from "@/components/icons";
import { useCardGlide } from "@/hooks/useCardGlide";
import type { Side } from "@/lib/motion";
import type { SetupPart } from "./parts";

interface SetupCardProps {
  part: SetupPart;
  /** Tells apart everything that the card can show. */
  shown: string;
  from: Side | null;
  /** The menu is beside it, with the heading of the page. */
  beside: boolean;
  /** The way up, by the name of what is there. */
  up: { name: string; busy: boolean; go: () => void } | null;
  titleRef: Ref<HTMLHeadingElement>;
  foot: ReactNode;
}

/** The part of Settings that is open, or what is open a level deeper in it. */
export default function SetupCard({
  part,
  shown,
  from,
  beside,
  up,
  titleRef,
  foot,
}: SetupCardProps) {
  const cardRef = useRef<HTMLDivElement>(null);
  const wordsRef = useRef<HTMLDivElement>(null);
  const { level } = part;
  const { title, content } = level ?? part;
  const Title = beside ? "h2" : "h1";
  useCardGlide(cardRef, wordsRef, shown, from !== null);

  return (
    <div
      ref={cardRef}
      className="setup-card gliding-card label-card"
      onKeyDown={(event) => {
        // The page leaves the keys alone in a field.
        if (level && event.key === "Escape" && !event.defaultPrevented) {
          event.preventDefault();
          up?.go();
        }
      }}
    >
      {up && (
        <button
          key={`up from ${shown}`}
          type="button"
          className="setup-up card-words"
          data-from={from === "right" ? from : undefined}
          aria-busy={up.busy}
          onClick={up.go}
        >
          <ChevronIcon back />
          {up.name}
        </button>
      )}
      <section
        // Each thing that opens starts at its top.
        key={`panel ${shown}`}
        className="setup-panel"
        aria-labelledby="setup-panel-heading"
        aria-busy={level?.work?.saving}
      >
        <div
          ref={wordsRef}
          className="setup-words card-words"
          data-from={from ?? undefined}
        >
          <div
            className="setup-title"
            data-room={level?.beside !== undefined || undefined}
          >
            <Title id="setup-panel-heading" ref={titleRef} tabIndex={-1}>
              {title}
            </Title>
            {level?.beside}
          </div>
          {!level && <p className="setup-hint">{part.hint}</p>}
          {content}
        </div>
      </section>
      {foot}
    </div>
  );
}
