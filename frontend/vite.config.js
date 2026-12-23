import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { resolve } from "node:path";
const proxy = {
  "/api": {
    target: process.env.FIRELINE_BACKEND || "http://127.0.0.1:8000",
    changeOrigin: true,
  },
};
export default defineConfig({
  plugins: [react()],
  server: {
    proxy,
    fs: { allow: [process.cwd(), resolve("../integration/phase6")] },
  },
  preview: { proxy },
});
