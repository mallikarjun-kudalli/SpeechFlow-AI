import { Clock, Download, Globe2, Pencil, Trash2 } from "lucide-react";
import type { TranscriptionRecord } from "../../types/transcription";
import { formatDurationSeconds } from "../../utils/env";
import { exportTranscriptFile } from "../../utils/exportTranscript";
import { formatCreatedAt, formatLanguageLabel } from "../../utils/format";

interface HistoryRecordListProps {
  records: readonly TranscriptionRecord[];
  onEdit: (record: TranscriptionRecord) => void;
  onRequestDelete: (record: TranscriptionRecord) => void;
}

function formatRecordDuration(durationSeconds: number): string {
  if (!Number.isFinite(durationSeconds) || durationSeconds < 0) {
    return "0.0s";
  }
  if (durationSeconds < 60) {
    return `${durationSeconds.toFixed(1)}s`;
  }
  return formatDurationSeconds(Math.round(durationSeconds));
}

export function HistoryRecordList({
  records,
  onEdit,
  onRequestDelete,
}: HistoryRecordListProps) {
  return (
    <ul
      aria-label="Saved transcriptions"
      className="divide-y divide-white/[0.06]"
    >
      {records.map((record) => {
        const languageLabel = formatLanguageLabel(record.language);
        const formattedDate = formatCreatedAt(record.created_at);
        const formattedDuration = formatRecordDuration(record.duration_seconds);

        return (
          <li
            key={record.id}
            className="group flex flex-col gap-4 px-5 py-4 transition-colors hover:bg-white/[0.02] sm:flex-row sm:items-start sm:justify-between"
          >
            <div className="min-w-0 flex-1 space-y-2">
              <div className="flex flex-wrap items-center gap-2.5">
                <button
                  type="button"
                  onClick={() => onEdit(record)}
                  className="max-w-full truncate text-left text-sm font-semibold text-zinc-100 transition-colors hover:text-indigo-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 rounded"
                >
                  {record.title}
                </button>
                <span className="inline-flex items-center gap-1 rounded-md border border-indigo-500/25 bg-indigo-500/10 px-2 py-0.5 text-[11px] font-medium text-indigo-300">
                  <Globe2 className="h-3 w-3" aria-hidden="true" />
                  <span>{languageLabel}</span>
                </span>
              </div>

              <button
                type="button"
                onClick={() => onEdit(record)}
                className="block w-full text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 rounded"
              >
                <p className="line-clamp-2 text-sm leading-relaxed text-zinc-400">
                  {record.transcription_text}
                </p>
              </button>

              <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-zinc-500">
                <span className="inline-flex items-center gap-1.5 tabular-nums">
                  <Clock className="h-3.5 w-3.5 text-zinc-500" aria-hidden="true" />
                  <span>{formattedDuration}</span>
                </span>
                <time dateTime={record.created_at}>{formattedDate}</time>
              </div>
            </div>

            <div className="flex shrink-0 items-center gap-2 self-end sm:self-center">
              <button
                type="button"
                onClick={() =>
                  exportTranscriptFile(
                    {
                      title: record.title,
                      text: record.transcription_text,
                      language: record.language,
                      durationSeconds: record.duration_seconds,
                      createdAt: record.created_at,
                    },
                    "txt"
                  )
                }
                aria-label={`Export ${record.title} as TXT`}
                title="Download as .txt"
                className="inline-flex items-center gap-1.5 rounded-xl border border-white/[0.08] bg-zinc-900/80 px-3 py-1.5 text-xs font-medium text-zinc-300 transition-colors hover:border-white/[0.16] hover:bg-zinc-800 hover:text-zinc-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
              >
                <Download className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Export</span>
              </button>
              <button
                type="button"
                onClick={() => onEdit(record)}
                aria-label={`Edit ${record.title}`}
                className="inline-flex items-center gap-1.5 rounded-xl border border-white/[0.08] bg-zinc-900/80 px-3 py-1.5 text-xs font-medium text-zinc-300 transition-colors hover:border-white/[0.16] hover:bg-zinc-800 hover:text-zinc-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
              >
                <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Edit</span>
              </button>
              <button
                type="button"
                onClick={() => onRequestDelete(record)}
                aria-label={`Delete ${record.title}`}
                className="inline-flex items-center gap-1.5 rounded-xl border border-white/[0.08] bg-zinc-900/80 px-3 py-1.5 text-xs font-medium text-zinc-400 transition-colors hover:border-rose-500/35 hover:bg-rose-500/10 hover:text-rose-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-500"
              >
                <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Delete</span>
              </button>
            </div>
          </li>
        );
      })}
    </ul>
  );
}
