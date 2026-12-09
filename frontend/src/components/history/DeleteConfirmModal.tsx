import { useEffect } from "react";
import { AlertCircle, Loader2, Trash2, X } from "lucide-react";
import type { TranscriptionRecord } from "../../types/transcription";

interface DeleteConfirmModalProps {
  record: TranscriptionRecord;
  isDeleting: boolean;
  errorMessage: string | null;
  onClose: () => void;
  onConfirmDelete: (record: TranscriptionRecord) => Promise<void>;
}

export function DeleteConfirmModal({
  record,
  isDeleting,
  errorMessage,
  onClose,
  onConfirmDelete,
}: DeleteConfirmModalProps) {
  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !isDeleting) {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isDeleting, onClose]);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-xs"
      role="presentation"
      onClick={() => {
        if (!isDeleting) {
          onClose();
        }
      }}
    >
      <div
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="delete-dialog-title"
        aria-describedby="delete-dialog-description"
        onClick={(event) => event.stopPropagation()}
        className="w-full max-w-md rounded-2xl border border-white/[0.1] bg-[#111319] shadow-2xl"
      >
        <div className="flex items-start justify-between gap-4 border-b border-white/[0.08] px-6 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-rose-500/30 bg-rose-500/10 text-rose-400">
              <Trash2 className="h-4 w-4" aria-hidden="true" />
            </div>
            <h3
              id="delete-dialog-title"
              className="text-base font-semibold text-zinc-100"
            >
              Delete Transcription
            </h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={isDeleting}
            aria-label="Close delete confirmation"
            className="rounded-lg p-1.5 text-zinc-400 transition-colors hover:bg-white/[0.06] hover:text-zinc-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 disabled:opacity-50"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <div className="space-y-4 p-6">
          <p
            id="delete-dialog-description"
            className="text-sm leading-relaxed text-zinc-300"
          >
            Are you sure you want to delete{" "}
            <strong className="font-semibold text-zinc-100">{record.title}</strong>? This
            action permanently removes the record from the database and cannot be undone.
          </p>

          {errorMessage && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-xl border border-rose-500/25 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-200"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" aria-hidden="true" />
              <span>{errorMessage}</span>
            </div>
          )}

          <div className="flex items-center justify-end gap-2.5 pt-2">
            <button
              type="button"
              onClick={onClose}
              disabled={isDeleting}
              autoFocus
              className="rounded-xl border border-white/[0.08] bg-zinc-900 px-4 py-2 text-xs font-medium text-zinc-300 transition-colors hover:bg-zinc-800 hover:text-zinc-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 disabled:opacity-50"
            >
              Cancel
            </button>
            <button
              type="button"
              onClick={() => void onConfirmDelete(record)}
              disabled={isDeleting}
              aria-busy={isDeleting}
              className="inline-flex items-center gap-2 rounded-xl bg-rose-600 px-4 py-2 text-xs font-medium text-white transition-colors hover:bg-rose-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-400 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {isDeleting && (
                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
              )}
              <span>{isDeleting ? "Deleting…" : "Delete"}</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
