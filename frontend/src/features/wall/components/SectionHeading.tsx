import { memo } from "react";
import type { HungHeading } from "@/features/wall/lib/hang";

interface SectionHeadingProps {
  heading: HungHeading;
  /** The position of its first artwork. */
  position: number;
  origin: number;
}

/** The words painted on the wall where a section starts. */
export default memo(function SectionHeading({
  heading: { title, detail, note, x, width, fontSize, maxLines },
  position,
  origin,
}: SectionHeadingProps) {
  return (
    <header
      className="hung-words hung-heading"
      data-section={position}
      style={{ left: x - origin, width }}
    >
      <h2
        className="wall-lettering"
        style={{ fontSize, WebkitLineClamp: maxLines }}
      >
        {title}
      </h2>
      {detail && <p className="line-clamp-3">{detail}</p>}
      <p>{note}</p>
    </header>
  );
});
