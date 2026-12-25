import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";
import { CONTENT_SECURITY_POLICY } from "./security-headers";

// A messenger only shows the picture for a link if index.html has its whole address.
const { SITE_ADDRESS = "" } = process.env;
process.env.VITE_SITE = SITE_ADDRESS && !SITE_ADDRESS.includes("://") ? `https://${SITE_ADDRESS}` : SITE_ADDRESS;

export default defineConfig({
  plugins: [react()],
  build: {
    // Fonts and pictures stay separate files, because the security policy blocks data: links.
    assetsInlineLimit: 0,
    // three.js is large but loads late. check-build.mjs guards the part everyone downloads.
    chunkSizeWarningLimit: 700,
    manifest: true,
  },
  server: {
    // For work on the screens with a real API beside them. In production Caddy does this.
    proxy: { "/api": process.env.API_ADDRESS ?? "http://localhost:8000" },
  },
  preview: {
    headers: {
      "Content-Security-Policy": CONTENT_SECURITY_POLICY,
      "X-Content-Type-Options": "nosniff",
      "Referrer-Policy": "no-referrer",
    },
  },
  test: {
    include: ["src/**/*.test.{ts,tsx}"],
    environment: "jsdom",
    restoreMocks: true,
  },
});
