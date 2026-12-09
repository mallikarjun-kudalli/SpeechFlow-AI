const DEV_DEFAULT_API_BASE_URL = "http://localhost:8000";

function isLocalhostApiUrl(url: string): boolean {
  return /^https?:\/\/(localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\]|::1)(:\d+)?(\/|$)/i.test(
    url.trim()
  );
}

function isBrowserRunningLocally(): boolean {
  if (typeof window === "undefined") {
    return true;
  }
  const host = window.location.hostname.toLowerCase();
  return host === "localhost" || host === "127.0.0.1" || host === "::1";
}

/**
 * Validate production API configuration so deployed builds never silently call localhost.
 */
export function getApiConfigurationError(): string | null {
  if (!import.meta.env.PROD) {
    return null;
  }

  const configured = import.meta.env.VITE_API_BASE_URL;
  if (typeof configured !== "string") {
    return "Frontend production build is missing VITE_API_BASE_URL configuration.";
  }

  const trimmed = configured.trim();
  if (trimmed && isLocalhostApiUrl(trimmed) && !isBrowserRunningLocally()) {
    return "Frontend production build points VITE_API_BASE_URL to localhost instead of a public backend URL.";
  }

  return null;
}

/**
 * Resolve the configured backend API base URL from Vite environment variables.
 * Uses http://localhost:8000 only during local development (DEV).
 */
export function getApiBaseUrl(): string {
  const configured = import.meta.env.VITE_API_BASE_URL;

  if (typeof configured !== "string") {
    return import.meta.env.DEV ? DEV_DEFAULT_API_BASE_URL : "";
  }

  const trimmed = configured.trim();
  if (!trimmed) {
    return "";
  }

  if (
    import.meta.env.PROD &&
    isLocalhostApiUrl(trimmed) &&
    !isBrowserRunningLocally()
  ) {
    return "";
  }

  return trimmed.replace(/\/+$/, "");
}

/**
 * Resolve a WebSocket URL corresponding to the configured backend API base URL.
 */
export function getWebSocketUrl(path: string): string {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const apiBase = getApiBaseUrl();

  if (!apiBase) {
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    return `${protocol}//${window.location.host}${normalizedPath}`;
  }

  const wsBase = apiBase
    .replace(/^https:\/\//i, "wss://")
    .replace(/^http:\/\//i, "ws://");
  return `${wsBase}${normalizedPath}`;
}

/**
 * Format a timestamp for compact UI display.
 */
export function formatTimeLabel(date: Date | null): string {
  if (!date) {
    return "Not checked";
  }

  return date.toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

/**
 * Format elapsed recording duration in MM:SS.
 */
export function formatDurationSeconds(totalSeconds: number): string {
  const safeSeconds = Math.max(0, Math.floor(totalSeconds));
  const minutes = Math.floor(safeSeconds / 60);
  const seconds = safeSeconds % 60;
  return `${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;
}
