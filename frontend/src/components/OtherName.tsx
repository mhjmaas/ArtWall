import { useLangOf } from "@/hooks/useLangOf";
import type { OtherName as Name } from "@/lib/nameMatches";

interface OtherNameProps extends Name {
  /** For what a screen reader tells about something else. */
  id?: string;
}

/** What something is called in another language, small below its name on the screen. */
export default function OtherName({ name, language, id }: OtherNameProps) {
  const langOf = useLangOf();
  return (
    <span id={id} className="line-below" lang={langOf(language)} title={name}>
      {name}
    </span>
  );
}
