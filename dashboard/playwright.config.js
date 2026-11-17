const { defineConfig } = require("@playwright/test");
const python = process.platform === "win32" ? "py" : "python";

module.exports = defineConfig({
  testDir: "./tests",
  testMatch: "*.spec.js",
  timeout: 30_000,
  use: {
    baseURL: "http://127.0.0.1:8000",
  },
  webServer: {
    command: `${python} -m uvicorn app.main:app --host 127.0.0.1 --port 8000`,
    url: "http://127.0.0.1:8000/",
    reuseExistingServer: true,
    timeout: 120_000,
  },
});
