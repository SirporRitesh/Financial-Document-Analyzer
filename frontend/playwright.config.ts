import { defineConfig, devices } from "@playwright/test";

const python =
  process.env.PYTHON ??
  (process.platform === "win32" ? "..\\backend\\.venv\\Scripts\\python.exe" : "python");
const BASE = "http://127.0.0.1:8765";

export default defineConfig({
  testDir: "e2e",
  // Playwright's usual console output, plus the report scripts/analyze_playwright_failures.py reads.
  reporter: [
    [process.env.CI ? "dot" : "list"],
    ["json", { outputFile: "test-results/results.json" }],
  ],
  use: { baseURL: BASE, trace: "retain-on-failure" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  // FastAPI serves the built app and the API from one origin, as in production.
  // Never reuse a running server: it might be a real one with a real key.
  webServer: {
    command: `npm run build && ${python} ../backend/tests/e2e_server.py`,
    url: `${BASE}/api/health`,
    reuseExistingServer: false,
    timeout: 120_000,
  },
});
