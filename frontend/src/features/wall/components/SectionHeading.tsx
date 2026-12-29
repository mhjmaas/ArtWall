import { memo } from "react";
import { useLangOf } from "@/hooks/useLangOf";
import type { HungHeading } from "@/features/wall/lib/hang";

interface SectionHeadingProps {
  heading: HungHeading;
  /** The position of its first artwork. */
  position: number;
  origin: number;
}

/** The words painted on the wall where a section starts. */
export default memo(function SectionHeading({
  heading: { title, language, otherName, detail, note, x, width, fontSize, maxLines },
  position,
  origin,
}: SectionHeadingProps) {
  const langOf = useLangOf();
  return (
    <header
      className="hung-words hung-heading"
      data-section={position}
      style={{ left: x - origin, width }}
    >
      <h2
        className="wall-lettering"
        lang={langOf(language)}
        style={{ fontSize, WebkitLineClamp: maxLines }}
      >
        {title}
      </h2>
      {otherName && (
        <p className="-mt-2" lang={langOf(otherName.language)}>
          {otherName.name}
        </p>
      )}
      {detail && <p className="line-clamp-3">{detail}</p>}
      <p>{note}</p>
    </header>
  );
});
