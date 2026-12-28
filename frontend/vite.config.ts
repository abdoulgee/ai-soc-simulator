import { fileURLToPath } from "node:url";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

const backendPort = process.env.SOCSIM_PORT ?? "8420";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: { "/api": { target: `http://127.0.0.1:${backendPort}`, ws: true } },
  },
  // The backend's Content-Security-Policy does not allow data: fonts, so never inline assets.
  build: { assetsInlineLimit: 0 },
  test: { environment: "jsdom", setupFiles: "./src/test/setup.ts", restoreMocks: true },
});
