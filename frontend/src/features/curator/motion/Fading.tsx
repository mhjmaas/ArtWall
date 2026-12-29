import { useRef, type ReactNode } from "react";
import { useCrossfade } from "./useCrossfade";

/** Words that fade out and make room for the next ones once they are about something
 * else. What they are in is to be positioned. */
export default function Fading({
  about,
  className,
  children,
}: {
  /** Tells apart what they can be about. */
  about: string;
  className: string;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDivElement>(null);
  useCrossfade(ref, "words");
  return (
    <div key={about} ref={ref} className={className}>
      {children}
    </div>
  );
}
