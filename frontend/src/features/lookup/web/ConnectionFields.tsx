import { useId } from "react";
import ConnectionBox from "@/components/ConnectionBox";
import EditField from "@/components/EditField";
import { ExternalIcon } from "@/components/icons";
import {
  ENGINES,
  isStored,
  TAVILY_KEY_PAGE,
  type Engine,
  type WebSearch,
} from "./api";
import type { WebConnection } from "./useWebConnection";
import { connectionWords, SENDS } from "./words";

interface ConnectionFieldsProps {
  web: WebSearch;
  connection: WebConnection;
  /** Shows the other service. Without it, that needs no question first. */
  onChoose?: (engine: Engine) => void;
}

/** Which service searches the web, and the key or address that it needs. */
export default function ConnectionFields({
  web,
  connection,
  onChoose = connection.choose,
}: ConnectionFieldsProps) {
  const { engine, check, problem } = connection;
  const wordsId = useId();
  const groupName = useId();
  const isTavily = engine === "tavily";
  const words = connectionWords(web, connection);
  const stored = isStored(web, engine);
  return (
    <div className="key-steps web-connection">
      <div className="segments" role="radiogroup" aria-label="Which search to use">
        {ENGINES.map(({ id, name }) => (
          <label key={id}>
            <input
              type="radio"
              name={groupName}
              checked={engine === id}
              onChange={() => onChoose(id)}
            />
            {name}
          </label>
        ))}
      </div>
      {isTavily ? (
        <ol>
          <li>
            <span>
              Sign up at Tavily, which is free and asks for no card, and copy
              your API key.
            </span>
            <a
              href={TAVILY_KEY_PAGE}
              className="button"
              target="_blank"
              rel="noopener noreferrer"
            >
              Get your key
              <ExternalIcon className="size-3.5" />
              <span className="sr-only">, opens in a new tab</span>
            </a>
          </li>
          <li>
            <span>Paste it here.</span>
          </li>
        </ol>
      ) : (
        <p className="web-about">
          SearXNG is a search engine that you run yourself. It costs nothing and
          needs no key.
        </p>
      )}
      <EditField
        // Each service has a field of its own.
        key={engine}
        label={isTavily ? "API key" : "Address"}
        origin={null}
        problem={problem}
      >
        {(control) => (
          <input
            {...control}
            aria-invalid={control["aria-invalid"] || words.state === "trouble"}
            aria-describedby={control["aria-describedby"] ?? wordsId}
            className="edit-input"
            // Browsers offer the user's saved passwords for a plain one.
            type={isTavily ? "password" : "url"}
            autoComplete={isTavily ? "new-password" : "off"}
            autoCapitalize="off"
            spellCheck={false}
            enterKeyHint="done"
            placeholder={
              isTavily
                ? stored
                  ? "A key is stored"
                  : undefined
                : "http://192.168.1.20:8080"
            }
            value={connection.typed}
            onChange={(event) => connection.change(event.target.value)}
            onBlur={connection.leave}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.nativeEvent.isComposing) {
                // Not for the form around it.
                event.preventDefault();
                connection.enter();
              }
            }}
          />
        )}
      </EditField>
      <ConnectionBox
        {...words}
        wordsId={wordsId}
        onTryAgain={check.state === "unknown" ? connection.tryAgain : undefined}
      />
      {stored && (
        <button type="button" className="text-link" onClick={connection.remove}>
          {isTavily ? "Remove the stored key" : "Remove the stored address"}
        </button>
      )}
      <p className="edit-note source-note">{SENDS[engine]}</p>
    </div>
  );
}
