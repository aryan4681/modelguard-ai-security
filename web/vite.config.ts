import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In dev, proxy API calls to the gateway so the browser can call same-origin /scans.
// The gateway base URL is overridable for container/k8s builds via VITE_API_BASE.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/scans": "http://localhost:8080",
      "/healthz": "http://localhost:8080",
    },
  },
});
