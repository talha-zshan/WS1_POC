/// <reference types="vitest/config" />
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The frontend calls the FastAPI backend under /api. In dev, Vite proxies /api
// to uvicorn (default :8000); in the built app FastAPI serves both, same-origin.
export default defineConfig({
  plugins: [react()],
  server: {
    // In dev, forward /api/* to uvicorn unchanged (FastAPI serves the API under
    // /api too, so the built app is same-origin with no path rewriting).
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
    },
  },
  test: {
    globals: true,
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
  },
});
