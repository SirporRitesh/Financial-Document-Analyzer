import { defineConfig, devices } from "@playwright/test";

const python =
  process.env.PYTHON ??
  (process.platform === "win32" ? "..\\backend\\.venv\\Scripts\\python.exe" : "python");
const API = "http://127.0.0.1:8765";
const WEB = "http://127.0.0.1:4173";

export default defineConfig({
  testDir: "e2e",
  use: { baseURL: WEB, trace: "retain-on-failure" },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  // Never reuse a running server: it might be a real one with a real key.
  webServer: [
    {
      command: `${python} ../backend/tests/e2e_server.py`,
      url: `${API}/api/health`,
      reuseExistingServer: false,
    },
    {
      command: "npm run build && npm run preview -- --host 127.0.0.1 --port 4173 --strictPort",
      url: WEB,
      env: { BACKEND_URL: API },
      reuseExistingServer: false,
      timeout: 120_000,
    },
  ],
});
