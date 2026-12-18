import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    watch: {
      // Docker Desktop on Windows doesn't forward inotify events across
      // bind mounts, so the default watcher silently misses file changes.
      usePolling: true,
      interval: 300,
    },
  },
});
