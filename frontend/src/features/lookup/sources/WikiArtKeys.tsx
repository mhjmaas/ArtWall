import { useId, type ComponentProps } from "react";
import ConnectionBox from "@/components/ConnectionBox";
import EditField from "@/components/EditField";
import { ExternalIcon } from "@/components/icons";
import type { Source } from "./api";
import { useWikiArtKeys, type WikiArtKeysState } from "@/features/lookup/sources/hooks/useWikiArtKeys";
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
): Words {
  const typing = codes.access_code !== "" || codes.secret_code !== "";
  const often = `WikiArt answers ${source.per_hour?.toLocaleString("en-GB")} times an hour, for free.`;
  const limits = hasCurator
    ? `${often} The Curator asks it when the other sources have no match.`
    : often;
  switch (check.state) {
    case "checking":
      return {
        state: "busy",
        title: "Checking your keys…",
        more: "Signing in at WikiArt.",
      };
    case "accepted":
      return { state: "connected", title: "Your keys work", more: limits };
    case "refused":
      return {
        state: "trouble",
        title: "WikiArt does not accept these keys",
        more: "Copy both again. It is easy to miss the first or last letter.",
      };
    case "unknown":
      return {
        state: "trouble",
        title: "The keys are not checked yet",
        more: check.reason,
      };
    case "none":
      if (!source.has_key) {
        return {
          state: "none",
          title: "No keys yet",
          more: "Artwall checks them as soon as both are here. They stay on your Artwall server.",
        };
      }
      return typing
        ? {
            state: "none",
            title: "Enter both keys",
            more: "Artwall checks them as soon as both are here. Until then, it uses the stored ones.",
          }
        : { state: "connected", title: "Your keys are stored", more: limits };
  }
}

const FIELDS: { name: keyof Codes; label: string }[] = [
  { name: "access_code", label: "Access code" },
  { name: "secret_code", label: "Secret code" },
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
  const keys = useWikiArtKeys(onChanged);
  const { check, codes, problems } = keys;
  const wordsId = useId();
  const wrong = check.state === "refused";
  return (
    <div className="key-steps">
      <ol>
        <li>
          <span>
            Sign up at WikiArt, which is free, and open the page with your keys.
          </span>
          <a
            href={KEYS_PAGE}
            className="button"
            target="_blank"
            rel="noopener noreferrer"
          >
            Get your keys
            <ExternalIcon className="size-3.5" />
            <span className="sr-only">, opens in a new tab</span>
          </a>
        </li>
        <li>
          <span>Copy both keys to here.</span>
        </li>
      </ol>
      <div className="source-pair">
        {FIELDS.map(({ name, label }) => (
          <EditField
            key={name}
            label={label}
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
                placeholder={source.has_key ? "A key is stored" : undefined}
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
        {...wordsFor(source, keys, hasCurator)}
        wordsId={wordsId}
        onTryAgain={check.state === "unknown" ? keys.tryAgain : undefined}
      />
      {source.has_key && (
        <button type="button" className="text-link" onClick={keys.remove}>
          Remove the stored keys
        </button>
      )}
    </div>
  );
}
