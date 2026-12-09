import { type FormEvent, useEffect, useState } from "react";
import { AlertCircle, Loader2, X } from "lucide-react";
import type { TranscriptionRecord } from "../../types/transcription";
import { formatDurationSeconds } from "../../utils/env";
import { formatCreatedAt, formatLanguageLabel } from "../../utils/format";

interface HistoryEditModalProps {
  record: TranscriptionRecord;
  isSubmitting: boolean;
  errorMessage: string | null;
  onClose: () => void;
  onSave: (id: string, title: string, transcriptionText: string) => Promise<void>;
}

export function HistoryEditModal({
  record,
  isSubmitting,
  errorMessage,
  onClose,
  onSave,
}: HistoryEditModalProps) {
  const [title, setTitle] = useState(record.title);
  const [transcriptionText, setTranscriptionText] = useState(record.transcription_text);
  const [validationError, setValidationError] = useState<string | null>(null);

  useEffect(() => {
    setTitle(record.title);
    setTranscriptionText(record.transcription_text);
    setValidationError(null);
  }, [record]);

  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !isSubmitting) {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isSubmitting, onClose]);

  const trimmedTitle = title.trim();
  const trimmedText = transcriptionText.trim();
  const hasChanges =
    trimmedTitle !== record.title.trim() ||
    trimmedText !== record.transcription_text.trim();

  const displayedError = validationError || errorMessage;

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (!trimmedTitle) {
      setValidationError("Title cannot be empty.");
      return;
    }
    if (!trimmedText) {
      setValidationError("Transcript text cannot be empty.");
      return;
    }

    setValidationError(null);
    await onSave(record.id, trimmedTitle, trimmedText);
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-xs"
      role="presentation"
      onClick={() => {
        if (!isSubmitting) {
          onClose();
        }
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="edit-transcription-dialog-title"
        onClick={(event) => event.stopPropagation()}
        className="w-full max-w-2xl rounded-2xl border border-white/[0.1] bg-[#111319] shadow-2xl"
      >
        <div className="flex items-start justify-between gap-4 border-b border-white/[0.08] px-6 py-4">
          <div>
            <h3
              id="edit-transcription-dialog-title"
              className="text-base font-semibold text-zinc-100"
            >
              Edit Transcription
            </h3>
            <p className="mt-1 text-xs text-zinc-400">
              {formatLanguageLabel(record.language)} ·{" "}
              {record.duration_seconds < 60
                ? `${record.duration_seconds.toFixed(1)}s`
                : formatDurationSeconds(Math.round(record.duration_seconds))}{" "}
              · Created {formatCreatedAt(record.created_at)}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={isSubmitting}
            aria-label="Close edit dialog"
            className="rounded-lg p-1.5 text-zinc-400 transition-colors hover:bg-white/[0.06] hover:text-zinc-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 disabled:opacity-50"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <form onSubmit={(event) => void handleSubmit(event)} className="space-y-4 p-6">
          {displayedError && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-xl border border-rose-500/25 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-200"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" aria-hidden="true" />
              <span>{displayedError}</span>
            </div>
          )}

          <div className="space-y-1.5">
            <label
              htmlFor="edit-title-input"
              className="block text-xs font-medium text-zinc-300"
            >
              Recording Title
            </label>
            <input
              id="edit-title-input"
              type="text"
              value={title}
              onChange={(event) => {
                setTitle(event.target.value);
                if (validationError) setValidationError(null);
              }}
              maxLength={255}
              disabled={isSubmitting}
              autoFocus
              className="w-full rounded-xl border border-white/[0.1] bg-[#09090b] px-3.5 py-2.5 text-sm text-zinc-100 placeholder:text-zinc-500 focus:border-indigo-500/70 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 disabled:opacity-60"
            />
          </div>

          <div className="space-y-1.5">
            <label
              htmlFor="edit-text-textarea"
              className="block text-xs font-medium text-zinc-300"
            >
              Transcript Text
            </label>
            <textarea
              id="edit-text-textarea"
              rows={8}
              value={transcriptionText}
              onChange={(event) => {
                setTranscriptionText(event.target.value);
                if (validationError) setValidationError(null);
              }}
              disabled={isSubmitting}
              className="w-full resize-y rounded-xl border border-white/[0.1] bg-[#09090b] px-3.5 py-2.5 text-sm leading-relaxed text-zinc-100 placeholder:text-zinc-500 focus:border-indigo-500/70 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 disabled:opacity-60"
            />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-white/[0.08] pt-4">
            <span className="text-xs text-zinc-500">
              Original creation timestamp is preserved on save.
            </span>
            <div className="flex items-center gap-2.5">
              <button
                type="button"
                onClick={onClose}
                disabled={isSubmitting}
                className="rounded-xl border border-white/[0.08] bg-zinc-900 px-4 py-2 text-xs font-medium text-zinc-300 transition-colors hover:bg-zinc-800 hover:text-zinc-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 disabled:opacity-50"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={isSubmitting || !hasChanges}
                aria-busy={isSubmitting}
                className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-medium text-white transition-colors hover:bg-indigo-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-400 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {isSubmitting && (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                )}
                <span>{isSubmitting ? "Saving…" : "Save Changes"}</span>
              </button>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
}
