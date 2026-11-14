
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    setupFiles: "./tests/setup.js",
    globals: true,
    css: true,
    include: ["tests/**/*.test.{js,jsx}"],
  },
  coverage: {
    reporter: ["text", "html"],
    include: ["src/**/*.{js,jsx}"],
    exclude: [
      "src/main.jsx",
      "tests/**",
      "src/**/*.css",
    ],
  },
});
