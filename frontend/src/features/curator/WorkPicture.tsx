import { useRef } from "react";
import { useLangOf } from "@/hooks/useLangOf";
import { useCrossfade } from "./motion/useCrossfade";
import { thumbnailOf } from "./queueApi";

/** The work that the Curator is at, whole in a black frame of its own shape. The frame
 * of the next work fades in over it. */
export default function WorkPicture({
  work,
  className = "",
}: {
  work: { id: string; title: string; title_language: string };
  className?: string;
}) {
  const langOf = useLangOf();
  const frameRef = useRef<HTMLDivElement>(null);
  useCrossfade(frameRef, "picture");
  return (
    <div
      className={`queue-picture ${className}`}
      data-item="picture"
      data-scales=""
    >
      <div key={work.id} ref={frameRef} className="queue-frame">
        <img
          src={thumbnailOf(work.id, "large")}
          alt={work.title}
          lang={langOf(work.title_language)}
        />
      </div>
    </div>
  );
}
