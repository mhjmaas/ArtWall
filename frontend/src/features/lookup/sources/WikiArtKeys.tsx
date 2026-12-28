import { useId, type ComponentProps } from "react";
import ConnectionBox from "@/components/ConnectionBox";
import EditField from "@/components/EditField";
import { ExternalIcon } from "@/components/icons";
import { useMessages } from "@/hooks/useMessages";
import type { Source } from "./api";
import { useWikiArtKeys, type WikiArtKeysState } from "@/features/lookup/sources/hooks/useWikiArtKeys";
import { messages, type SourceWords } from "./messages";
import { KEYS_PAGE, type Codes } from "./wikiArtApi";

type Words = Pick<
  ComponentProps<typeof ConnectionBox>,
  "state" | "title" | "more"
>;

/** How it is with the keys, in words. */
function wordsFor(
  source: Source,
  { check, codes }: WikiArtKeysState,
  hasCurator: boolean,
  words: SourceWords["keys"],
): Words {
  const typing = codes.access_code !== "" || codes.secret_code !== "";
  const limits = words.limits(source.per_hour ?? 0, hasCurator);
  switch (check.state) {
    case "checking":
      return { state: "busy", ...words.checking };
    case "accepted":
      return { state: "connected", title: words.accepted, more: limits };
    case "refused":
      return { state: "trouble", ...words.refused };
    case "unknown":
      return { state: "trouble", title: words.notChecked, more: check.reason };
    case "none":
      if (!source.has_key) {
        return { state: "none", ...words.none };
      }
      return typing
        ? { state: "none", ...words.half }
        : { state: "connected", title: words.keysStored, more: limits };
  }
}

const FIELDS: { name: keyof Codes; label: "access" | "secret" }[] = [
  { name: "access_code", label: "access" },
  { name: "secret_code", label: "secret" },
];

interface WikiArtKeysProps {
  source: Source;
  /** There is a Curator to tell about, or may be. */
  hasCurator?: boolean;
  /** The keys were stored or removed. */
  onChanged: (wikiArt: Source) => void;
}

/** How to get the free keys of WikiArt, and where to enter them. */
export default function WikiArtKeys({
  source,
  hasCurator = true,
  onChanged,
}: WikiArtKeysProps) {
  const words = useMessages(messages).keys;
  const keys = useWikiArtKeys(onChanged);
  const { check, codes, problems } = keys;
  const wordsId = useId();
  const wrong = check.state === "refused";
  return (
    <div className="key-steps">
      <ol>
        <li>
          <span>{words.signUp}</span>
          <a
            href={KEYS_PAGE}
            className="button"
            target="_blank"
            rel="noopener noreferrer"
          >
            <span>
              {words.get((unseen) => (
                <span className="sr-only">{unseen}</span>
              ))}
            </span>
            <ExternalIcon className="size-3.5" />
          </a>
        </li>
        <li>
          <span>{words.copy}</span>
        </li>
      </ol>
      <div className="source-pair">
        {FIELDS.map(({ name, label }) => (
          <EditField
            key={name}
            label={words[label]}
            origin={null}
            problem={problems[name]}
          >
            {(control) => (
              <input
                {...control}
                aria-invalid={control["aria-invalid"] || wrong}
                aria-describedby={control["aria-describedby"] ?? wordsId}
                className="edit-input"
                // Browsers offer the user's saved passwords for a plain one.
                type="password"
                autoComplete="new-password"
                autoCapitalize="off"
                spellCheck={false}
                enterKeyHint="done"
                placeholder={source.has_key ? words.stored : undefined}
                value={codes[name]}
                onChange={(event) => keys.change(name, event.target.value)}
                onBlur={keys.leave}
                onKeyDown={(event) => {
                  if (event.key === "Enter" && !event.nativeEvent.isComposing) {
                    // Not for the form around it.
                    event.preventDefault();
                    keys.leave();
                  }
                }}
              />
            )}
          </EditField>
        ))}
      </div>
      <ConnectionBox
        {...wordsFor(source, keys, hasCurator, words)}
        wordsId={wordsId}
        onTryAgain={check.state === "unknown" ? keys.tryAgain : undefined}
      />
      {source.has_key && (
        <button type="button" className="text-link" onClick={keys.remove}>
          {words.remove}
        </button>
      )}
    </div>
  );
}
