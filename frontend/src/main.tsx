import { createRoot } from "react-dom/client";
import App from "@/app/App";
import "@/app/index.css";
import { LanguageContext } from "@/hooks/useMessages";
import { fitHomeAssistantToScreen } from "@/lib/homeAssistantHeight";
import { ignoreDroppedFiles } from "@/lib/droppedFiles";
import { followHomeAssistantInsets } from "@/lib/homeAssistantInsets";
import { pageLanguage } from "@/lib/language/language";
import { whenAddressIsKnown } from "@/lib/navigation/homeAssistantFrame";

const rootElement = document.getElementById("root");

if (!rootElement) {
  throw new Error("Artwall root element was not found");
}

const root = createRoot(rootElement);
ignoreDroppedFiles();
fitHomeAssistantToScreen();
// Before the first render, which waits for the same message.
followHomeAssistantInsets();
whenAddressIsKnown(() =>
  root.render(
    <LanguageContext value={pageLanguage()}>
      <App />
    </LanguageContext>,
  ),
);
