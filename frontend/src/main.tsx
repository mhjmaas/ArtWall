import { createRoot } from "react-dom/client";
import App from "@/app/App";
import LanguageProvider from "@/app/LanguageProvider";
import "@/app/index.css";
import { fitHomeAssistantToScreen } from "@/lib/homeAssistantHeight";
import { ignoreDroppedFiles } from "@/lib/droppedFiles";
import { followHomeAssistantInsets } from "@/lib/homeAssistantInsets";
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
    <LanguageProvider>
      <App />
    </LanguageProvider>,
  ),
);
