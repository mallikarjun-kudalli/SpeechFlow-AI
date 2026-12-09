import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  Filter,
  Loader2,
  Mic,
  RefreshCw,
  Search,
  X,
} from "lucide-react";
import { EmptyState } from "../components/common/EmptyState";
import { DeleteConfirmModal } from "../components/history/DeleteConfirmModal";
import { HistoryEditModal } from "../components/history/HistoryEditModal";
import { HistoryRecordList } from "../components/history/HistoryRecordList";
import {
  deleteTranscription,
  listTranscriptions,
  updateTranscription,
} from "../services/transcriptionService";
import {
  SUPPORTED_LANGUAGES,
  type LanguageFilterValue,
  type TranscriptionRecord,
} from "../types/transcription";

const PAGE_SIZE = 10;

export function HistoryPage() {
  const [searchInput, setSearchInput] = useState("");
  const [appliedSearch, setAppliedSearch] = useState("");
  const [languageFilter, setLanguageFilter] = useState<LanguageFilterValue>("all");
  const [page, setPage] = useState(1);
  const [refreshTick, setRefreshTick] = useState(0);

  const [records, setRecords] = useState<TranscriptionRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(0);
  const [hasLoadedOnce, setHasLoadedOnce] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [feedbackMessage, setFeedbackMessage] = useState<string | null>(null);

  const [editingRecord, setEditingRecord] = useState<TranscriptionRecord | null>(null);
  const [isSavingEdit, setIsSavingEdit] = useState(false);
  const [editError, setEditError] = useState<string | null>(null);

  const [deletingRecord, setDeletingRecord] = useState<TranscriptionRecord | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  // Debounce free-text search and reset page to 1 when filter changes.
  useEffect(() => {
    const trimmed = searchInput.trim();
    if (trimmed === appliedSearch) {
      return;
    }

    const timeoutId = window.setTimeout(() => {
      setAppliedSearch(trimmed);
      setPage(1);
    }, 300);

    return () => window.clearTimeout(timeoutId);
  }, [appliedSearch, searchInput]);

  useEffect(() => {
    const controller = new AbortController();

    async function fetchHistory() {
      setIsLoading(true);
      setErrorMessage(null);

      try {
        const response = await listTranscriptions(
          {
            page,
            page_size: PAGE_SIZE,
            search: appliedSearch || undefined,
            language: languageFilter === "all" ? undefined : languageFilter,
          },
          controller.signal
        );

        setRecords(response.items);
        setTotal(response.total);
        setTotalPages(response.total_pages);
        setHasLoadedOnce(true);

        if (response.total_pages > 0 && page > response.total_pages) {
          setPage(response.total_pages);
        }
      } catch (error) {
        if (error instanceof DOMException && error.name === "AbortError") {
          return;
        }
        const message =
          error instanceof Error
            ? error.message
            : "Failed to load saved transcriptions.";
        setFeedbackMessage(null);
        setErrorMessage(message);
      } finally {
        if (!controller.signal.aborted) {
          setIsLoading(false);
        }
      }
    }

    void fetchHistory();
    return () => controller.abort();
  }, [appliedSearch, languageFilter, page, refreshTick]);

  const hasActiveFilters = appliedSearch.length > 0 || languageFilter !== "all";
  const isClearable = searchInput.trim().length > 0 || languageFilter !== "all";

  const handleLanguageChange = (nextLanguage: LanguageFilterValue) => {
    setLanguageFilter(nextLanguage);
    setPage(1);
  };

  const handleClearFilters = () => {
    setSearchInput("");
    setAppliedSearch("");
    setLanguageFilter("all");
    setPage(1);
  };

  const handleRefresh = useCallback(() => {
    setRefreshTick((tick) => tick + 1);
  }, []);

  const handleOpenEdit = (record: TranscriptionRecord) => {
    setEditError(null);
    setEditingRecord(record);
  };

  const handleSaveEdit = async (
    id: string,
    title: string,
    transcriptionText: string
  ) => {
    setIsSavingEdit(true);
    setEditError(null);

    try {
      const updated = await updateTranscription(id, {
        title,
        transcription_text: transcriptionText,
      });

      setRecords((prev) =>
        prev.map((item) => (item.id === updated.id ? updated : item))
      );
      setEditingRecord(null);
      setFeedbackMessage(`Updated "${updated.title}".`);
    } catch (error) {
      const message =
        error instanceof Error
          ? error.message
          : "Failed to save changes to transcription.";
      setEditError(message);
    } finally {
      setIsSavingEdit(false);
    }
  };

  const handleRequestDelete = (record: TranscriptionRecord) => {
    setDeleteError(null);
    setDeletingRecord(record);
  };

  const handleConfirmDelete = async (record: TranscriptionRecord) => {
    setIsDeleting(true);
    setDeleteError(null);

    try {
      await deleteTranscription(record.id);
      setDeletingRecord(null);
      setFeedbackMessage(`Deleted "${record.title}".`);

      if (records.length === 1 && page > 1) {
        setPage((current) => Math.max(1, current - 1));
      } else {
        setRefreshTick((tick) => tick + 1);
      }
    } catch (error) {
      const message =
        error instanceof Error
          ? error.message
          : "Failed to delete transcription. The record was not removed.";
      setDeleteError(message);
    } finally {
      setIsDeleting(false);
    }
  };

  const startIndex = total === 0 ? 0 : (page - 1) * PAGE_SIZE + 1;
  const endIndex = Math.min(total, page * PAGE_SIZE);

  return (
    <div className="space-y-6">
      {/* Page heading */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h2 className="text-xl font-semibold tracking-tight text-zinc-50 sm:text-2xl">
            Transcription History
          </h2>
          <p className="mt-1 text-sm text-zinc-400">
            Search, filter, edit, and manage your saved voice transcriptions.
          </p>
        </div>

        <button
          type="button"
          onClick={handleRefresh}
          disabled={isLoading}
          className="inline-flex items-center gap-2 self-start rounded-xl border border-white/[0.08] bg-[#111319] px-3.5 py-2 text-xs font-medium text-zinc-300 transition-colors hover:border-white/[0.16] hover:bg-zinc-900 hover:text-zinc-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 disabled:opacity-60 sm:self-auto"
        >
          <RefreshCw
            className={`h-3.5 w-3.5 ${isLoading ? "animate-spin text-indigo-400" : ""}`}
            aria-hidden="true"
          />
          <span>{isLoading ? "Refreshing…" : "Refresh"}</span>
        </button>
      </div>

      {/* Feedback banner after edit / delete */}
      {feedbackMessage && (
        <div
          role="status"
          className="flex items-center justify-between gap-3 rounded-xl border border-emerald-500/25 bg-emerald-500/10 px-4 py-3 text-xs text-emerald-200"
        >
          <span className="inline-flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" aria-hidden="true" />
            <span>{feedbackMessage}</span>
          </span>
          <button
            type="button"
            onClick={() => setFeedbackMessage(null)}
            aria-label="Dismiss notification"
            className="rounded p-1 text-emerald-300/80 transition-colors hover:bg-emerald-500/20 hover:text-emerald-100"
          >
            <X className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>
      )}

      {/* Search & Filter toolbar */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <div className="relative flex-1">
          <Search
            className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-zinc-500"
            aria-hidden="true"
          />
          <label htmlFor="history-search" className="sr-only">
            Search transcriptions by title or content
          </label>
          <input
            id="history-search"
            type="search"
            value={searchInput}
            onChange={(event) => setSearchInput(event.target.value)}
            placeholder="Search by title or transcript text…"
            className="w-full rounded-xl border border-white/[0.08] bg-[#111319] py-2.5 pr-4 pl-10 text-sm text-zinc-100 placeholder:text-zinc-500 transition-colors focus:border-indigo-500/60 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
          />
        </div>

        <div className="flex items-center gap-2.5">
          <div className="relative">
            <Filter
              className="pointer-events-none absolute top-1/2 left-3 h-3.5 w-3.5 -translate-y-1/2 text-zinc-500"
              aria-hidden="true"
            />
            <label htmlFor="history-language-filter" className="sr-only">
              Filter by language
            </label>
            <select
              id="history-language-filter"
              value={languageFilter}
              onChange={(event) =>
                handleLanguageChange(event.target.value as LanguageFilterValue)
              }
              className="rounded-xl border border-white/[0.08] bg-[#111319] py-2.5 pr-8 pl-9 text-sm text-zinc-200 transition-colors focus:border-indigo-500/60 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
            >
              <option value="all">All Languages</option>
              {SUPPORTED_LANGUAGES.map((lang) => (
                <option key={lang.code} value={lang.code}>
                  {lang.label}
                </option>
              ))}
            </select>
          </div>

          {isClearable && (
            <button
              type="button"
              onClick={handleClearFilters}
              className="inline-flex items-center gap-1.5 rounded-xl border border-white/[0.08] bg-[#111319] px-3.5 py-2.5 text-xs font-medium text-zinc-300 transition-colors hover:border-white/[0.16] hover:bg-zinc-900 hover:text-zinc-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
            >
              <X className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Clear</span>
            </button>
          )}
        </div>
      </div>

      {/* Main history list card */}
      <section
        aria-label="Transcription history records"
        className="overflow-hidden rounded-2xl border border-white/[0.08] bg-[#111319]"
      >
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/[0.07] px-5 py-3 text-xs text-zinc-400">
          <span>
            {errorMessage
              ? "Unable to load transcriptions"
              : total === 0
                ? hasLoadedOnce
                  ? "0 transcriptions"
                  : "Loading transcriptions…"
                : `Showing ${startIndex}–${endIndex} of ${total} ${total === 1 ? "transcription" : "transcriptions"}`}
          </span>
          {!errorMessage && totalPages > 1 && (
            <span className="tabular-nums text-zinc-500">
              Page {page} of {totalPages}
            </span>
          )}
        </div>

        {errorMessage ? (
          <div className="flex flex-col items-center justify-center px-6 py-12 text-center">
            <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-xl border border-rose-500/25 bg-rose-500/10 text-rose-400">
              <AlertCircle className="h-5 w-5" aria-hidden="true" />
            </div>
            <h3 className="text-sm font-medium text-zinc-100">
              Could not load transcription history
            </h3>
            <p className="mt-1.5 max-w-md text-xs leading-relaxed text-zinc-400">
              {errorMessage}
            </p>
            <button
              type="button"
              onClick={handleRefresh}
              className="mt-4 inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-medium text-white transition-colors hover:bg-indigo-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-400"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Retry</span>
            </button>
          </div>
        ) : isLoading && !hasLoadedOnce ? (
          <div
            role="status"
            className="flex flex-col items-center justify-center gap-3 px-6 py-16 text-center"
          >
            <Loader2
              className="h-6 w-6 animate-spin text-indigo-400"
              aria-hidden="true"
            />
            <p className="text-sm text-zinc-400">Loading saved transcriptions…</p>
          </div>
        ) : records.length === 0 ? (
          hasActiveFilters ? (
            <div className="px-6 py-12 text-center">
              <EmptyState
                icon={Search}
                title="No matching transcriptions"
                description="No saved recordings match your current search query or language filter."
                className="py-4"
              />
              <button
                type="button"
                onClick={handleClearFilters}
                className="mt-2 inline-flex items-center gap-1.5 rounded-xl border border-white/[0.1] bg-zinc-900 px-4 py-2 text-xs font-medium text-zinc-200 transition-colors hover:bg-zinc-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
              >
                <X className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Clear filters</span>
              </button>
            </div>
          ) : (
            <div className="px-6 py-12 text-center">
              <EmptyState
                icon={Clock}
                title="No transcriptions saved yet"
                description="Record speech on the New Transcription page and save the completed transcript to see it here."
                className="py-4"
              />
              <Link
                to="/"
                className="mt-2 inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-medium text-white transition-colors hover:bg-indigo-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-400"
              >
                <Mic className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Go to New Transcription</span>
              </Link>
            </div>
          )
        ) : (
          <div className={isLoading ? "opacity-65 transition-opacity" : undefined}>
            <HistoryRecordList
              records={records}
              onEdit={handleOpenEdit}
              onRequestDelete={handleRequestDelete}
            />
          </div>
        )}

        {/* Pagination footer */}
        {totalPages > 1 && !errorMessage && (
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-white/[0.07] px-5 py-3.5">
            <span className="text-xs text-zinc-500">
              Page {page} of {totalPages}
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setPage((current) => Math.max(1, current - 1))}
                disabled={page <= 1 || isLoading}
                className="inline-flex items-center gap-1.5 rounded-xl border border-white/[0.08] bg-zinc-900 px-3 py-1.5 text-xs font-medium text-zinc-300 transition-colors hover:bg-zinc-800 hover:text-zinc-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 disabled:cursor-not-allowed disabled:opacity-40"
              >
                <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Previous</span>
              </button>
              <button
                type="button"
                onClick={() =>
                  setPage((current) => Math.min(totalPages, current + 1))
                }
                disabled={page >= totalPages || isLoading}
                className="inline-flex items-center gap-1.5 rounded-xl border border-white/[0.08] bg-zinc-900 px-3 py-1.5 text-xs font-medium text-zinc-300 transition-colors hover:bg-zinc-800 hover:text-zinc-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 disabled:cursor-not-allowed disabled:opacity-40"
              >
                <span>Next</span>
                <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            </div>
          </div>
        )}
      </section>

      {editingRecord && (
        <HistoryEditModal
          record={editingRecord}
          isSubmitting={isSavingEdit}
          errorMessage={editError}
          onClose={() => {
            if (!isSavingEdit) {
              setEditingRecord(null);
              setEditError(null);
            }
          }}
          onSave={handleSaveEdit}
        />
      )}

      {deletingRecord && (
        <DeleteConfirmModal
          record={deletingRecord}
          isDeleting={isDeleting}
          errorMessage={deleteError}
          onClose={() => {
            if (!isDeleting) {
              setDeletingRecord(null);
              setDeleteError(null);
            }
          }}
          onConfirmDelete={handleConfirmDelete}
        />
      )}
    </div>
  );
}
