import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig(({ command }) => ({
  base: command === "build" ? "/static/" : "/",
  plugins: [react(), tailwindcss()],
  resolve: {
    // "@/lib/api" is src/lib/api, as tsconfig.json's paths say.
    alias: { "@": "/src" },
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
