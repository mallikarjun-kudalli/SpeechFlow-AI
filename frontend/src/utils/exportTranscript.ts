import { formatCreatedAt, formatLanguageLabel } from "./format";

export type TranscriptExportFormat = "txt" | "json";

export interface ExportTranscriptInput {
  title?: string | null;
  text: string;
  language?: string | null;
  durationSeconds?: number | null;
  createdAt?: string | null;
}

/**
 * Build a sanitized lowercase filename for a downloaded transcript file.
 */
export function buildExportFilename(
  title: string | null | undefined,
  languageCode: string | null | undefined,
  extension: TranscriptExportFormat
): string {
  const slug = (title ?? "")
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 60);

  const langSuffix =
    languageCode && languageCode.trim() && languageCode !== "unknown"
      ? `-${languageCode.trim().toLowerCase().replace(/[^a-z0-9]/g, "")}`
      : "";

  const baseName = slug || `speechflow-transcript${langSuffix}`;
  return `${baseName}.${extension}`;
}

/**
 * Format a transcript and its metadata into UTF-8 plain text.
 */
export function formatTranscriptAsText(input: ExportTranscriptInput): string {
  const lines: string[] = [
    `Title: ${input.title?.trim() || "SpeechFlow AI Transcript"}`,
    `Language: ${formatLanguageLabel(input.language)}`,
  ];

  if (
    typeof input.durationSeconds === "number" &&
    Number.isFinite(input.durationSeconds) &&
    input.durationSeconds >= 0
  ) {
    lines.push(`Duration: ${input.durationSeconds.toFixed(1)}s`);
  }

  if (input.createdAt) {
    lines.push(`Created: ${formatCreatedAt(input.createdAt)}`);
  }

  lines.push("", input.text.trim(), "");
  return lines.join("\n");
}

/**
 * Serialize a transcript and its metadata into pretty-printed UTF-8 JSON.
 */
export function formatTranscriptAsJson(input: ExportTranscriptInput): string {
  return JSON.stringify(
    {
      application: "SpeechFlow AI",
      title: input.title?.trim() || "SpeechFlow AI Transcript",
      language: input.language?.trim().toLowerCase() || "auto",
      duration_seconds:
        typeof input.durationSeconds === "number" && Number.isFinite(input.durationSeconds)
          ? input.durationSeconds
          : null,
      created_at: input.createdAt ?? null,
      exported_at: new Date().toISOString(),
      transcription_text: input.text.trim(),
    },
    null,
    2
  );
}

/**
 * Trigger a safe client-side file download for a transcript in TXT or JSON format.
 */
export function exportTranscriptFile(
  input: ExportTranscriptInput,
  format: TranscriptExportFormat
): void {
  if (typeof document === "undefined" || typeof URL === "undefined") {
    return;
  }

  const trimmedText = input.text.trim();
  if (!trimmedText) {
    return;
  }

  const content =
    format === "json" ? formatTranscriptAsJson(input) : formatTranscriptAsText(input);
  const mimeType =
    format === "json"
      ? "application/json;charset=utf-8"
      : "text/plain;charset=utf-8";
  const filename = buildExportFilename(input.title, input.language, format);

  const blob = new Blob([content], { type: mimeType });
  const objectUrl = URL.createObjectURL(blob);

  const anchor = document.createElement("a");
  anchor.href = objectUrl;
  anchor.download = filename;
  anchor.style.display = "none";
  document.body.appendChild(anchor);
  anchor.click();
  document.body.removeChild(anchor);

  window.setTimeout(() => {
    URL.revokeObjectURL(objectUrl);
  }, 0);
}
