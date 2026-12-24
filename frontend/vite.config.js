import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { resolve } from "node:path";
import { existsSync } from "node:fs";
const submission = resolve("../outputs/blackout/blackout_submission.csv");
const missionFiles = [
  "core_reference/terrain.csv",
  "core_reference/resources.csv",
  "weather_packets.csv",
  "thermal_packets.csv",
];
const proxy = {
  "/api": {
    target: process.env.FIRELINE_BACKEND || "http://127.0.0.1:8000",
    changeOrigin: true,
  },
};
export default defineConfig(({ command }) => ({
  // Only inspect the checkout when Vite serves the default local API.
  define: {
    __LOCAL_MISSION_MISSING__: JSON.stringify(
      command === "serve" &&
        !process.env.FIRELINE_BACKEND &&
        missionFiles.some(
          (name) => !existsSync(resolve("../datasets/blackout/raw", name)),
        ),
    ),
  },
  plugins: [react()],
  server: {
    proxy,
    fs: {
      allow: [process.cwd(), resolve("../integration/phase6"), submission],
    },
  },
  preview: { proxy },
}));
