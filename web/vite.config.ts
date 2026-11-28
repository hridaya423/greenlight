import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": "http://localhost:8787",
      "/media": {
        target: "http://localhost:8787",
        bypass: (req) => (req.url?.startsWith("/media/runs/sample/") ? req.url : undefined),
      },
    },
  },
});
