import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

interface NodeGlobalLike {
  process?: {
    env?: Record<string, string | undefined>;
  };
}

function getProcessEnv(): Record<string, string | undefined> {
  return (globalThis as NodeGlobalLike).process?.env ?? {};
}

function isLocalhostUrl(url: string): boolean {
  return /^https?:\/\/(localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\]|::1)(:\d+)?(\/|$)/i.test(
    url.trim()
  );
}

export default defineConfig(({ command, mode }) => {
  const processEnv = getProcessEnv();
  const fileEnv = loadEnv(mode, "..", "VITE_");
  const configuredApiUrl =
    processEnv.VITE_API_BASE_URL ?? fileEnv.VITE_API_BASE_URL;

  if (command === "build" && mode === "production") {
    if (configuredApiUrl === undefined) {
      throw new Error(
        "Production build blocked: VITE_API_BASE_URL is not set. Set VITE_API_BASE_URL to your deployed backend HTTPS URL (or '' for same-origin proxy). Pass '--mode preview' for local preview builds."
      );
    }

    if (configuredApiUrl.trim() && isLocalhostUrl(configuredApiUrl)) {
      throw new Error(
        `Production build blocked: VITE_API_BASE_URL cannot point to localhost (${configuredApiUrl.trim()}). Set VITE_API_BASE_URL to your public HTTPS backend URL (or pass '--mode preview' for local preview builds).`
      );
    }
  }

  return {
    plugins: [react(), tailwindcss()],
    envDir: "..",
    server: {
      port: 5173,
    },
  };
});
