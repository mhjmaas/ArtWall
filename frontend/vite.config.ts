import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig, type Plugin } from "vite";
import { LANGUAGES, type Language } from "./src/lib/language/language";
import { en } from "./src/lib/language/page/en";
import { nl } from "./src/lib/language/page/nl";

const WORDS = { en, nl };

/** Fill in what the page says before any script runs, or without scripts. */
function pageIn(language: Language, page: string): string {
  const { title, withoutScript } = WORDS[language];
  return page
    .replace(/<html lang="[^"]*">/, `<html lang="${language}">`)
    .replace("<title></title>", `<title>${title}</title>`)
    .replace("<noscript></noscript>", `<noscript>${withoutScript}</noscript>`);
}

/** Make a page for each language, of which the server gives the one that was chosen
 * (shell/page.py). While developing there is one, in English, which follows the choice
 * as soon as Artwall tells it. */
const pageInEachLanguage: Plugin = {
  name: "artwall-page-in-each-language",
  enforce: "post",
  transformIndexHtml(page, { server }) {
    return server ? pageIn("en", page) : page;
  },
  generateBundle(_, files) {
    const built = files["index.html"];
    if (built?.type !== "asset") {
      throw new Error("The build has no page");
    }
    const page = String(built.source);
    delete files["index.html"];
    for (const language of LANGUAGES) {
      this.emitFile({
        type: "asset",
        fileName: `index.${language}.html`,
        source: pageIn(language, page),
      });
    }
  },
};

export default defineConfig(({ command }) => ({
  // Built files find each other from where they are, so that they work under any
  // prefix. The server writes their addresses in the page (shell/router.py).
  base: command === "build" ? "./" : "/",
  plugins: [react(), tailwindcss(), pageInEachLanguage],
  resolve: {
    // As tsconfig.json's paths say.
    alias: {
      "@": "/src",
      // The codes that the server tells, which the frontend has words for.
      "@artwall/codes.json": decodeURIComponent(
        new URL("../backend/src/artwall/core/codes.json", import.meta.url)
          .pathname,
      ),
    },
  },
  server: {
    proxy: {
      "/api": "http://127.0.0.1:8080",
    },
  },
  build: {
    outDir: "../backend/src/artwall/static",
    emptyOutDir: true,
  },
}));
