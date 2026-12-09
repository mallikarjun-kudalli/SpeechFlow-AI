import { useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  Bookmark,
  Check,
  CheckCircle2,
  Copy,
  Download,
  FileText,
  Loader2,
  RotateCcw,
} from "lucide-react";
import { exportTranscriptFile } from "../../utils/exportTranscript";
import {
  SUPPORTED_LANGUAGES,
  type LanguageCode,
  type RecordingState,
  type TranscriptionRecord,
} from "../../types/transcription";
import { EmptyState } from "../common/EmptyState";

export type SaveStatus = "idle" | "saving" | "saved" | "error";

interface TranscriptionPanelProps {
  selectedLanguage: LanguageCode;
  recordingState: RecordingState;
  transcriptText: string;
  committedText: string;
  partialText: string;
  detectedLanguage: string | null;
  languageProbability: number | null;
  processingTimeSeconds: number | null;
  title: string;
  saveStatus: SaveStatus;
  saveError: string | null;
  savedRecord: TranscriptionRecord | null;
  onTitleChange: (value: string) => void;
  onSaveTranscription: () => void;
  onClearTranscript: () => void;
}

export function TranscriptionPanel({
  selectedLanguage,
  recordingState,
  transcriptText,
  committedText,
  partialText,
  detectedLanguage,
  languageProbability,
  processingTimeSeconds,
  title,
  saveStatus,
  saveError,
  savedRecord,
  onTitleChange,
  onSaveTranscription,
  onClearTranscript,
}: TranscriptionPanelProps) {
  const [copied, setCopied] = useState(false);

  const activeLanguage =
    SUPPORTED_LANGUAGES.find((item) => item.code === selectedLanguage) ??
    SUPPORTED_LANGUAGES[0];

  const isStreamingActive =
    recordingState === "recording" ||
    recordingState === "stopping" ||
    recordingState === "processing";

  const trimmedText = transcriptText.trim();
  const wordCount = trimmedText ? trimmedText.split(/\s+/).length : 0;
  const charCount = transcriptText.length;

  const canSaveSession = recordingState === "completed" && trimmedText.length > 0;
  const isSaving = saveStatus === "saving";
  const isSaved = saveStatus === "saved" && savedRecord !== null;
  const isSaveButtonEnabled = canSaveSession && !isSaving && !isSaved;

  const detectedConfidenceLabel =
    detectedLanguage && detectedLanguage !== "unknown"
      ? languageProbability && languageProbability > 0
        ? `${detectedLanguage.toUpperCase()} · ${Math.round(languageProbability * 100)}%`
        : detectedLanguage.toUpperCase()
      : null;

  const handleCopy = async () => {
    if (!trimmedText || typeof navigator === "undefined" || !navigator.clipboard) {
      return;
    }
    try {
      await navigator.clipboard.writeText(trimmedText);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      // Ignore clipboard permission failures gracefully.
    }
  };

  const handleExport = (format: "txt" | "json") => {
    if (!trimmedText) {
      return;
    }
    exportTranscriptFile(
      {
        title: title.trim() || savedRecord?.title || "SpeechFlow Transcript",
        text: trimmedText,
        language:
          detectedLanguage && detectedLanguage !== "unknown"
            ? detectedLanguage
            : selectedLanguage,
        durationSeconds: savedRecord?.duration_seconds ?? null,
        createdAt: savedRecord?.created_at ?? null,
      },
      format
    );
  };

  return (
    <section
      aria-label="Transcription workspace"
      className="flex flex-col rounded-2xl border border-white/[0.08] bg-[#111319]"
    >
      {/* Workspace header */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/[0.07] px-5 py-4">
        <div className="flex flex-wrap items-center gap-2.5">
          <h2 className="text-sm font-semibold text-zinc-100">Transcript</h2>
          <span className="rounded-md border border-indigo-500/25 bg-indigo-500/10 px-2 py-0.5 text-xs font-medium text-indigo-300">
            {activeLanguage.label}
          </span>
          {detectedConfidenceLabel && (
            <span className="rounded-md border border-white/[0.08] bg-zinc-900 px-2 py-0.5 font-mono text-[11px] text-zinc-300">
              Detected: {detectedConfidenceLabel}
            </span>
          )}
          {isStreamingActive && (
            <span className="inline-flex items-center gap-1.5 text-xs text-indigo-300">
              <Loader2 className="h-3 w-3 animate-spin" aria-hidden="true" />
              <span>
                {recordingState === "recording" ? "Updating live…" : "Finalizing…"}
              </span>
            </span>
          )}
        </div>

        <div className="flex items-center gap-2">
          {trimmedText && (
            <>
              <button
                type="button"
                onClick={() => void handleCopy()}
                aria-label="Copy transcript text"
                className="inline-flex items-center gap-1.5 rounded-xl border border-white/[0.08] bg-zinc-900/80 px-3 py-2 text-xs font-medium text-zinc-300 transition-colors hover:border-white/[0.16] hover:bg-zinc-800 hover:text-zinc-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
              >
                {copied ? (
                  <Check className="h-3.5 w-3.5 text-emerald-400" aria-hidden="true" />
                ) : (
                  <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                )}
                <span>{copied ? "Copied" : "Copy"}</span>
              </button>

              {!isStreamingActive && (
                <>
                  <button
                    type="button"
                    onClick={() => handleExport("txt")}
                    aria-label="Export transcript as TXT"
                    title="Download transcript (.txt)"
                    className="inline-flex items-center gap-1.5 rounded-xl border border-white/[0.08] bg-zinc-900/80 px-2.5 py-2 text-xs font-medium text-zinc-300 transition-colors hover:border-white/[0.16] hover:bg-zinc-800 hover:text-zinc-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
                  >
                    <Download className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>.txt</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => handleExport("json")}
                    aria-label="Export transcript as JSON"
                    title="Download transcript (.json)"
                    className="inline-flex items-center gap-1.5 rounded-xl border border-white/[0.08] bg-zinc-900/80 px-2.5 py-2 text-xs font-medium text-zinc-300 transition-colors hover:border-white/[0.16] hover:bg-zinc-800 hover:text-zinc-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
                  >
                    <Download className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>.json</span>
                  </button>

                  <button
                    type="button"
                    onClick={onClearTranscript}
                    aria-label="Clear transcript"
                    title="Clear transcript"
                    className="inline-flex items-center justify-center rounded-xl border border-white/[0.08] bg-zinc-900/80 p-2 text-zinc-400 transition-colors hover:border-white/[0.16] hover:bg-zinc-800 hover:text-zinc-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
                  >
                    <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                  </button>
                </>
              )}
            </>
          )}

          <button
            type="button"
            onClick={onSaveTranscription}
            disabled={!isSaveButtonEnabled}
            aria-disabled={!isSaveButtonEnabled}
            aria-busy={isSaving}
            title={
              isSaved
                ? "Transcription already saved to History"
                : !canSaveSession
                  ? "Available once recording finishes with recognized speech"
                  : "Save this completed transcription to History"
            }
            className={
              isSaved
                ? "inline-flex items-center gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3.5 py-2 text-xs font-medium text-emerald-300"
                : isSaveButtonEnabled
                  ? "inline-flex items-center gap-2 rounded-xl border border-indigo-400/30 bg-indigo-600 px-3.5 py-2 text-xs font-medium text-white shadow-sm transition-colors hover:bg-indigo-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-400"
                  : "inline-flex cursor-not-allowed items-center gap-2 rounded-xl border border-white/[0.08] bg-zinc-900/80 px-3.5 py-2 text-xs font-medium text-zinc-500"
            }
          >
            {isSaving ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
            ) : isSaved ? (
              <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
            ) : (
              <Bookmark className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            <span>
              {isSaving
                ? "Saving…"
                : isSaved
                  ? "Saved"
                  : saveStatus === "error"
                    ? "Retry Save"
                    : "Save Transcription"}
            </span>
          </button>
        </div>
      </div>

      {/* Title editor & save feedback for completed recordings */}
      {canSaveSession && (
        <div className="space-y-3 border-b border-white/[0.07] bg-zinc-950/40 px-5 py-4">
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:gap-3">
            <label
              htmlFor="recording-title-input"
              className="shrink-0 text-xs font-medium text-zinc-300"
            >
              Title
            </label>
            <input
              id="recording-title-input"
              type="text"
              value={title}
              onChange={(event) => onTitleChange(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && isSaveButtonEnabled) {
                  event.preventDefault();
                  onSaveTranscription();
                }
              }}
              maxLength={255}
              disabled={isSaving || isSaved}
              placeholder="Enter a descriptive title for this recording"
              className="w-full rounded-xl border border-white/[0.1] bg-[#09090b] px-3.5 py-2 text-sm text-zinc-100 placeholder:text-zinc-500 focus:border-indigo-500/70 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 disabled:cursor-not-allowed disabled:opacity-60"
            />
          </div>

          {isSaved && savedRecord && (
            <div
              role="status"
              className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-emerald-500/25 bg-emerald-500/10 px-3.5 py-2.5 text-xs text-emerald-200"
            >
              <span className="inline-flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" aria-hidden="true" />
                <span>
                  Saved <strong className="font-medium text-emerald-100">{savedRecord.title}</strong>{" "}
                  to History.
                </span>
              </span>
              <Link
                to="/history"
                className="font-medium text-emerald-300 underline decoration-emerald-400/50 underline-offset-2 hover:text-emerald-200"
              >
                View in History
              </Link>
            </div>
          )}

          {saveStatus === "error" && saveError && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-xl border border-rose-500/25 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-200"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" aria-hidden="true" />
              <div className="space-y-0.5">
                <p className="font-medium text-rose-100">{saveError}</p>
                <p className="text-rose-300/80">
                  Your transcript is preserved below so you can fix the issue and retry saving.
                </p>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Transcript display area */}
      <div className="flex min-h-[240px] flex-1 flex-col p-6 sm:p-8">
        {trimmedText ? (
          <div
            aria-live="polite"
            className="max-w-prose space-y-2 text-sm leading-relaxed text-zinc-100 sm:text-base"
          >
            <p className="whitespace-pre-wrap">
              {committedText && partialText && recordingState === "recording" ? (
                <>
                  <span>{committedText} </span>
                  <span className="text-zinc-300">{partialText}</span>
                </>
              ) : (
                <span>{transcriptText}</span>
              )}
            </p>
          </div>
        ) : (
          <div className="flex flex-1 items-center justify-center">
            <EmptyState
              icon={FileText}
              title={
                recordingState === "recording"
                  ? "Listening for speech…"
                  : isStreamingActive
                    ? "Processing audio window…"
                    : recordingState === "completed"
                      ? "No intelligible speech detected"
                      : "Your spoken words will appear here"
              }
              description={
                recordingState === "recording"
                  ? "Speak naturally into your microphone. Partial transcript updates appear incrementally every few seconds."
                  : isStreamingActive
                    ? "Running final Whisper pass over the recorded audio."
                    : "Click Start Recording to stream microphone audio to Whisper in near real time."
              }
              badge={`Active language: ${activeLanguage.description}`}
            />
          </div>
        )}
      </div>

      {/* Workspace footer */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-white/[0.07] px-5 py-3 text-xs text-zinc-500">
        <span>
          {wordCount} {wordCount === 1 ? "word" : "words"} · {charCount}{" "}
          {charCount === 1 ? "character" : "characters"}
        </span>
        <span>
          {isSaved
            ? "Saved to database history"
            : processingTimeSeconds !== null
              ? `Last pass: ${processingTimeSeconds.toFixed(2)}s${canSaveSession ? " · Edit title above to save" : ""}`
              : "Near-real-time rolling Whisper transcription"}
        </span>
      </div>
    </section>
  );
}
