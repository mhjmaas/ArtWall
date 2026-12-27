import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig(({ command }) => ({
  // Built files find each other from where they are, so that they work under any
  // prefix. The server writes their addresses in the page (shell/router.py).
  base: command === "build" ? "./" : "/",
  plugins: [react(), tailwindcss()],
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
