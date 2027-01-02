import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  // Local dev: `python dashboard/scripts/dev_api.py` serves the API on 8787.
  server: { fs: { allow: [".."] }, proxy: { "/api": "http://127.0.0.1:8787", "/shop": "http://127.0.0.1:8787" } },
  preview: { proxy: { "/api": "http://127.0.0.1:8787", "/shop": "http://127.0.0.1:8787" } },
});
