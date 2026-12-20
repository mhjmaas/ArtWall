import { createRoot } from "react-dom/client";
import App from "@/app/App";
import "@/app/index.css";

const rootElement = document.getElementById("root");

if (!rootElement) {
  throw new Error("Artwall root element was not found");
}

createRoot(rootElement).render(<App />);
