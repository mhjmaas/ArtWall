import { useId } from "react";
import ConnectionBox from "@/components/ConnectionBox";
import EditField from "@/components/EditField";
import { ExternalIcon } from "@/components/icons";
import { useMessages } from "@/hooks/useMessages";
import {
  ENGINES,
  isStored,
  TAVILY_KEY_PAGE,
  type WebSearch,
} from "./api";
import { messages } from "./messages";
import type { WebConnection } from "./useWebConnection";
import { connectionWords } from "./words";

interface ConnectionFieldsProps {
  web: WebSearch;
  connection: WebConnection;
}

/** Which service searches the web, and the key or address that it needs. */
export default function ConnectionFields({
  web,
  connection,
}: ConnectionFieldsProps) {
  const allWords = useMessages(messages);
  const words = allWords.connection;
  const { engine, check, problem } = connection;
  const wordsId = useId();
  const groupName = useId();
  const isTavily = engine === "tavily";
  const state = connectionWords(web, connection, allWords);
  const stored = isStored(web, engine);
  return (
    <div className="key-steps web-connection">
      <div className="segments" role="radiogroup" aria-label={words.choose}>
        {ENGINES.map((id) => (
          <label key={id}>
            <input
              type="radio"
              name={groupName}
              checked={engine === id}
              onChange={() => connection.choose(id)}
            />
            {words.engines[id]}
          </label>
        ))}
      </div>
      {isTavily ? (
        <ol>
          <li>
            <span>{words.signUp}</span>
            <a
              href={TAVILY_KEY_PAGE}
              className="button"
              target="_blank"
              rel="noopener noreferrer"
            >
              <span>
                {words.getKey((unseen) => (
                  <span className="sr-only">{unseen}</span>
                ))}
              </span>
              <ExternalIcon className="size-3.5" />
            </a>
          </li>
          <li>
            <span>{words.paste}</span>
          </li>
        </ol>
      ) : (
        <p className="web-about">{words.aboutSearxng}</p>
      )}
      <EditField
        // Each service has a field of its own.
        key={engine}
        label={words.credential[engine]}
        origin={null}
        problem={problem}
      >
        {(control) => (
          <input
            {...control}
            aria-invalid={control["aria-invalid"] || state.state === "trouble"}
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
                  ? words.keyStored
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
        {...state}
        wordsId={wordsId}
        onTryAgain={check.state === "unknown" ? connection.tryAgain : undefined}
      />
      {stored && (
        <button type="button" className="text-link" onClick={connection.remove}>
          {words.remove[engine]}
        </button>
      )}
      <p className="edit-note source-note">{words.sends[engine]}</p>
    </div>
  );
}
