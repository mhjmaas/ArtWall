import { useId } from "react";
import CoverPicture from "./CoverPicture";
import type { Option } from "@/features/filters/lib/drawerOptions";
import { ChevronIcon, HeartIcon, SearchIcon } from "@/components/icons";
import OtherName from "@/components/OtherName";
import { useLangOf } from "@/hooks/useLangOf";
import { useMessages } from "@/hooks/useMessages";
import { sharedMessages } from "@/lib/language/messages";
import { messages } from "@/features/filters/messages";

interface OptionRowProps<T> {
  option: Option<T>;
  onToggle: (value: T) => void;
  /** Go on to the options inside this one. */
  onOpen?: (value: T) => void;
  /** Whether the options inside this one are showing. */
  opened?: boolean;
  tabIndex?: number;
  onFocus?: () => void;
}

/** One option: a checkbox as wide as the row, and a way into what is inside. */
export default function OptionRow<T>({
  option,
  onToggle,
  onOpen,
  opened,
  tabIndex,
  onFocus,
}: OptionRowProps<T>) {
  const {
    name,
    language,
    otherName: matched,
    apart,
    detail,
    count,
    mark,
    cover,
    icon,
    opens,
    value,
  } = option;
  const { options } = useMessages(messages);
  const { labels, number } = useMessages(sharedMessages);
  const lang = useLangOf()(language);
  const countId = useId();
  const otherNameId = useId();
  const included = mark === "included";
  // One line does both: what has the words of a search tells it apart too.
  const otherName = matched ?? apart;
  let spokenName = name;
  if (icon === "favorite") {
    spokenName = options.favorites;
  } else if (icon === "saved-search") {
    spokenName = labels.savedSearch(name);
  }
  return (
    <>
      <label className="option-choice" data-mark={mark}>
        <input
          ref={(box) => {
            if (box) {
              box.indeterminate = mark === "partly";
            }
          }}
          type="checkbox"
          checked={mark === "on" || included}
          // A name with words of ours around it, as of a saved search, has no language.
          lang={lang}
          aria-label={spokenName}
          aria-describedby={otherName ? `${otherNameId} ${countId}` : countId}
          // Not really disabled, so that the keyboard can pass it.
          aria-disabled={included || undefined}
          tabIndex={tabIndex}
          onFocus={onFocus}
          onChange={() => {
            if (!included) {
              onToggle(value);
            }
          }}
        />
        <span className="option-box" aria-hidden="true">
          {mark !== "off" && (
            <svg
              viewBox="0 0 12 12"
              className="size-3"
              fill="none"
              stroke="currentColor"
              strokeWidth="2.25"
            >
              <path d={mark === "partly" ? "M2 6h8" : "M1.500 6.500l3 3 6-7"} />
            </svg>
          )}
        </span>
        {cover !== undefined && <CoverPicture cover={cover} />}
        <span
          className="option-name"
          title={detail ? `${detail} / ${name}` : name}
        >
          <span
            lang={lang}
            className={detail || otherName ? "line-clamp-1" : "line-clamp-2"}
          >
            {name}
          </span>
          {detail && <span className="line-below">{detail}</span>}
          {otherName && <OtherName id={otherNameId} {...otherName} />}
        </span>
        {icon === "favorite" && <HeartIcon filled={mark === "on"} />}
        {icon === "saved-search" && (
          <SearchIcon className="size-[15px]" label={options.savedSearch} />
        )}
        <span className="option-count">{number(count)}</span>
        <span id={countId} hidden>
          {options.about(count, detail, included)}
        </span>
      </label>
      {opens && onOpen && (
        <button
          type="button"
          className="option-open"
          aria-label={options.open(name)}
          aria-expanded={opened}
          tabIndex={tabIndex}
          onClick={() => onOpen(value)}
        >
          <ChevronIcon />
        </button>
      )}
    </>
  );
}
