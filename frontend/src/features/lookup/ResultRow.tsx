import { useLayoutEffect, useRef, useState } from "react";
import { useLangOf } from "@/hooks/useLangOf";
import { useLanguage } from "@/hooks/useLanguage";
import { useMessages } from "@/hooks/useMessages";
import type { FoundResult } from "@/lib/lookupApi";
import { withPrefix } from "@/lib/navigation/prefix";
import { languageToShow, textToShow } from "@/lib/textsByLanguage";
import { messages } from "./messages";

interface ResultRowProps {
  result: FoundResult;
  chosen: boolean;
  onChoose: () => void;
}

/** A small picture, only there to recognize the artwork by. */
function ResultPicture({
  url,
  notShared,
}: {
  url: string | null;
  notShared: boolean;
}) {
  const words = useMessages(messages);
  const [failed, setFailed] = useState(false);
  return (
    <span className="result-picture">
      {url && !failed ? (
        <img src={withPrefix(url)} alt="" loading="lazy" onError={() => setFailed(true)} />
      ) : (
        <span className="result-no-picture">
          {notShared ? words.pictureNotShared : words.noPicture}
        </span>
      )}
    </span>
  );
}

/** Something that a source found. Whether it is the artwork is up to the user. */
export default function ResultRow({
  result,
  chosen,
  onChoose,
}: ResultRowProps) {
  const words = useMessages(messages);
  const { language } = useLanguage();
  const langOf = useLangOf();
  const {
    titles,
    artist_names: names,
    year,
    source,
    link,
    picture_url: picture,
  } = result;
  const rowRef = useRef<HTMLLIElement>(null);
  useLayoutEffect(() => {
    // What can be done with it takes room from the list.
    if (chosen) {
      rowRef.current?.scrollIntoView({ block: "nearest" });
    }
  }, [chosen]);
  const title = textToShow(titles, language) ?? words.untitled;
  const maker = [textToShow(names, language), year].filter(Boolean).join(", ");
  return (
    <li
      ref={rowRef}
      className="result-row"
      data-chosen={chosen || undefined}
    >
      <ResultPicture url={picture} notShared={result.picture_not_shared} />
      <div className="min-w-0">
        {/* Its ground is the whole row, except for the link. */}
        <button
          type="button"
          className="result-pick"
          aria-pressed={chosen}
          onClick={onChoose}
        >
          <b lang={langOf(languageToShow(titles, language))}>{title}</b>
          {maker && <span>{maker}</span>}
        </button>
        {link ? (
          <a
            href={link}
            target="_blank"
            rel="noopener noreferrer"
            className="result-link"
          >
            {words.seeAt(source, title, (unseen) => (
              <span className="sr-only">{unseen}</span>
            ))}
          </a>
        ) : (
          <span className="result-source">{source}</span>
        )}
      </div>
    </li>
  );
}
