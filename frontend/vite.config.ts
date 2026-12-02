import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Where the dev server proxies /api (override when the API is not on localhost:8000).
const target = (globalThis as { process?: { env: Record<string, string | undefined> } }).process?.env.VITE_API_TARGET ?? "http://localhost:8000";

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { "/api": target } },
});
