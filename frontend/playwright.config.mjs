import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "tests",
  testMatch: /browser.spec.mjs/,
  workers: 1,
  use: {
    launchOptions: { executablePath: process.env.CHROMIUM_PATH },
    baseURL: "http://127.0.0.1:5173",
  },
  webServer: {
    env: { VITE_API_ORIGIN: "http://127.0.0.1:8000" },
    command: process.env.MB_TEST_BUILD
      ? "npm run preview -- --host 127.0.0.1"
      : "npm run dev -- --host 127.0.0.1",
    url: "http://127.0.0.1:5173",
    reuseExistingServer: false,
  },
  projects: [
    { name: "desktop", use: { viewport: { width: 1366, height: 900 } } },
    { name: "phone", use: { viewport: { width: 390, height: 844 } } },
  ],
});
