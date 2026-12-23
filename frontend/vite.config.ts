import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Le navigateur ne parle qu'à Vite, qui transmet au backend FastAPI.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: {
      "/api": "http://127.0.0.1:8000",
      "/ws": { target: "ws://127.0.0.1:8000", ws: true },
    },
  },
});
