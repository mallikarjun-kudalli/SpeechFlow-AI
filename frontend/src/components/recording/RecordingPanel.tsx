import { AlertCircle, Clock, Loader2, Mic, Play, Square } from "lucide-react";
import type { RecordingState } from "../../types/transcription";
import { cn } from "../../utils/cn";
import { formatDurationSeconds } from "../../utils/env";
import { WaveformVisualizer } from "./WaveformVisualizer";

interface RecordingPanelProps {
  recordingState: RecordingState;
  elapsedSeconds: number;
  activeMimeType: string | null;
  statusMessage: string | null;
  errorMessage: string | null;
  waveformLevels: readonly number[];
  onStartRecording: () => void;
  onStopRecording: () => void;
}

const STATUS_BADGE_MAP: Record<
  RecordingState,
  { badge: string; dot: string; label: string }
> = {
  idle: {
    badge: "border-white/[0.08] bg-zinc-900/90 text-zinc-300",
    dot: "bg-zinc-500",
    label: "Ready",
  },
  requesting_permission: {
    badge: "border-indigo-500/25 bg-indigo-500/10 text-indigo-200",
    dot: "bg-indigo-400 animate-pulse",
    label: "Allow Microphone",
  },
  connecting: {
    badge: "border-amber-500/25 bg-amber-500/10 text-amber-200",
    dot: "bg-amber-400 animate-pulse",
    label: "Connecting",
  },
  recording: {
    badge: "border-rose-500/30 bg-rose-500/12 text-rose-200",
    dot: "bg-rose-400 animate-pulse",
    label: "Recording",
  },
  processing: {
    badge: "border-indigo-500/30 bg-indigo-500/12 text-indigo-200",
    dot: "bg-indigo-400 animate-pulse",
    label: "Processing",
  },
  stopping: {
    badge: "border-indigo-500/30 bg-indigo-500/12 text-indigo-200",
    dot: "bg-indigo-400 animate-pulse",
    label: "Finalizing",
  },
  completed: {
    badge: "border-emerald-500/25 bg-emerald-500/10 text-emerald-300",
    dot: "bg-emerald-400",
    label: "Completed",
  },
  error: {
    badge: "border-rose-500/30 bg-rose-500/10 text-rose-200",
    dot: "bg-rose-400",
    label: "Error",
  },
};

export function RecordingPanel({
  recordingState,
  elapsedSeconds,
  activeMimeType,
  statusMessage,
  errorMessage,
  waveformLevels,
  onStartRecording,
  onStopRecording,
}: RecordingPanelProps) {
  const statusStyle = STATUS_BADGE_MAP[recordingState];
  const isRecording = recordingState === "recording";
  const isBusyTransition =
    recordingState === "requesting_permission" ||
    recordingState === "connecting" ||
    recordingState === "processing" ||
    recordingState === "stopping";
  const canStart =
    recordingState === "idle" ||
    recordingState === "completed" ||
    recordingState === "error";
  const canStop = isRecording;

  return (
    <section
      aria-label="Audio recording controls"
      className="flex flex-col justify-between rounded-2xl border border-white/[0.08] bg-[#111319] p-5 sm:p-6"
    >
      {/* Status & timer bar */}
      <div className="flex items-center justify-between gap-3">
        <div
          role="status"
          aria-live="polite"
          className={cn(
            "inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-medium",
            statusStyle.badge
          )}
        >
          <span
            className={cn("h-1.5 w-1.5 rounded-full", statusStyle.dot)}
            aria-hidden="true"
          />
          <span>{statusStyle.label}</span>
        </div>

        <div
          className="inline-flex items-center gap-1.5 rounded-lg border border-white/[0.06] bg-zinc-950/70 px-2.5 py-1 font-mono text-xs tabular-nums text-zinc-300"
          aria-label="Elapsed recording time"
        >
          <Clock className="h-3.5 w-3.5 text-zinc-500" aria-hidden="true" />
          <span>{formatDurationSeconds(elapsedSeconds)}</span>
        </div>
      </div>

      {/* Prominent circular mic control */}
      <div className="my-5 flex flex-col items-center text-center">
        <div
          className={cn(
            "rounded-full border p-2.5 transition-colors",
            isRecording
              ? "border-rose-500/35 bg-rose-500/[0.08]"
              : "border-indigo-500/20 bg-indigo-500/[0.04]"
          )}
        >
          <button
            type="button"
            disabled={isBusyTransition}
            onClick={isRecording ? onStopRecording : onStartRecording}
            aria-label={
              isRecording
                ? "Stop voice recording"
                : isBusyTransition
                  ? "Processing recording"
                  : recordingState === "error"
                    ? "Retry voice recording"
                    : "Start voice recording"
            }
            className={cn(
              "flex h-20 w-20 items-center justify-center rounded-full border text-white shadow-lg transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:ring-offset-zinc-950 disabled:cursor-not-allowed disabled:opacity-60",
              isRecording
                ? "border-rose-400/40 bg-rose-600 shadow-rose-950/50 hover:bg-rose-500 active:scale-[0.98] focus-visible:ring-rose-400"
                : "border-indigo-400/30 bg-indigo-600 shadow-indigo-950/50 hover:bg-indigo-500 active:scale-[0.98] focus-visible:ring-indigo-400"
            )}
          >
            {isBusyTransition ? (
              <Loader2 className="h-7 w-7 animate-spin" aria-hidden="true" />
            ) : isRecording ? (
              <Square className="h-6 w-6 fill-current" aria-hidden="true" />
            ) : (
              <Mic className="h-7 w-7" aria-hidden="true" />
            )}
          </button>
        </div>

        <p className="mt-4 min-h-[1.25rem] text-xs text-zinc-400">
          {statusMessage ??
            "Click Start Recording to grant microphone access and transcribe speech."}
        </p>

        {/* Action buttons */}
        <div className="mt-5 grid w-full grid-cols-1 gap-2.5 sm:flex sm:w-auto sm:flex-wrap sm:items-center sm:justify-center sm:gap-3">
          <button
            type="button"
            disabled={!canStart}
            onClick={onStartRecording}
            className="inline-flex w-full items-center justify-center gap-2 whitespace-nowrap rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-indigo-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-400 disabled:cursor-not-allowed disabled:bg-zinc-800 disabled:text-zinc-500 sm:w-auto sm:min-w-[152px]"
          >
            <Play className="h-3.5 w-3.5 shrink-0 fill-current" aria-hidden="true" />
            <span>
              {recordingState === "completed"
                ? "Record Again"
                : recordingState === "error"
                  ? "Try Again"
                  : "Start Recording"}
            </span>
          </button>

          <button
            type="button"
            disabled={!canStop}
            aria-disabled={!canStop}
            onClick={onStopRecording}
            className={cn(
              "inline-flex w-full items-center justify-center gap-2 whitespace-nowrap rounded-xl border px-4 py-2.5 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-400 sm:w-auto sm:min-w-[144px]",
              canStop
                ? "border-rose-500/40 bg-rose-500/15 text-rose-200 hover:bg-rose-500/25"
                : "cursor-not-allowed border-white/[0.08] bg-zinc-900/70 text-zinc-500"
            )}
          >
            <Square className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>Stop Recording</span>
          </button>
        </div>
      </div>

      {/* Waveform area + error/format info */}
      <div className="space-y-3">
        <WaveformVisualizer isRecording={isRecording} levels={waveformLevels} />

        {activeMimeType && recordingState !== "idle" && !errorMessage && (
          <p className="text-center font-mono text-[11px] text-zinc-500">
            Audio format: {activeMimeType}
          </p>
        )}

        {errorMessage && (
          <div
            role="alert"
            className="flex items-start gap-2.5 rounded-xl border border-rose-500/25 bg-rose-500/[0.08] px-3.5 py-2.5 text-xs leading-relaxed text-rose-200"
          >
            <AlertCircle
              className="mt-0.5 h-4 w-4 shrink-0 text-rose-400"
              aria-hidden="true"
            />
            <span>{errorMessage}</span>
          </div>
        )}
      </div>
    </section>
  );
}
