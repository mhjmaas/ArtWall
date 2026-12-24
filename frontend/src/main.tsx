import { createRoot } from "react-dom/client";
import App from "@/app/App";
import "@/app/index.css";
import { fitHomeAssistantToScreen } from "@/lib/homeAssistantHeight";
import { whenAddressIsKnown } from "@/lib/navigation/homeAssistantFrame";

const rootElement = document.getElementById("root");

if (!rootElement) {
  throw new Error("Artwall root element was not found");
}

const root = createRoot(rootElement);
fitHomeAssistantToScreen();
whenAddressIsKnown(() => root.render(<App />));
