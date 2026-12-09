import { SUPPORTED_LANGUAGES } from "../types/transcription";

const EXTRA_LANGUAGE_LABELS: Record<string, string> = {
  unknown: "Unknown",
};

export function formatLanguageLabel(code: string | null | undefined): string {
  if (!code) {
    return "Unknown";
  }

  const normalized = code.trim().toLowerCase();
  const matched = SUPPORTED_LANGUAGES.find((item) => item.code === normalized);
  if (matched) {
    return matched.label;
  }

  if (normalized in EXTRA_LANGUAGE_LABELS) {
    return EXTRA_LANGUAGE_LABELS[normalized];
  }

  try {
    if (typeof Intl !== "undefined" && "DisplayNames" in Intl) {
      const displayNames = new Intl.DisplayNames(["en"], { type: "language" });
      const resolved = displayNames.of(normalized);
      if (resolved) {
        return resolved;
      }
    }
  } catch {
    // Fallback to uppercase code below when locale code is non-standard.
  }

  return normalized.toUpperCase();
}

export function formatCreatedAt(isoTimestamp: string): string {
  const parsed = new Date(isoTimestamp);
  if (Number.isNaN(parsed.getTime())) {
    return isoTimestamp;
  }

  return new Intl.DateTimeFormat(undefined, {
    year: "numeric",
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  }).format(parsed);
}

export function buildDefaultTranscriptionTitle(
  languageCode: string | null | undefined,
  recordedAt: Date = new Date()
): string {
  const languageLabel =
    languageCode && languageCode !== "auto" && languageCode !== "unknown"
      ? formatLanguageLabel(languageCode)
      : "Voice";

  const timestamp = new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  }).format(recordedAt);

  return `${languageLabel} Recording - ${timestamp}`;
}
