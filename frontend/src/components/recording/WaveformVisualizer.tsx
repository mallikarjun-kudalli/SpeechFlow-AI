import { cn } from "../../utils/cn";

interface WaveformVisualizerProps {
  isRecording: boolean;
  levels: readonly number[];
}

export function WaveformVisualizer({
  isRecording,
  levels,
}: WaveformVisualizerProps) {
  return (
    <div className="rounded-xl border border-white/[0.06] bg-zinc-950/75 px-4 py-4">
      <div className="mb-3 flex items-center justify-between text-[11px] text-zinc-500">
        <span>Audio Waveform</span>
        <span className={cn("font-mono", isRecording && "text-indigo-300")}>
          {isRecording ? "Live Input" : "Idle"}
        </span>
      </div>

      <div
        className="flex h-14 items-center justify-center gap-1"
        role="img"
        aria-label={
          isRecording
            ? "Live microphone audio waveform"
            : "Audio waveform visualization waiting for microphone input"
        }
      >
        {levels.map((height, index) => {
          const isCenterAccent = index >= 10 && index <= 21;
          return (
            <span
              key={index}
              style={{ height: `${height}%` }}
              className={cn(
                "w-1 rounded-full transition-[height,background-color] duration-75",
                isRecording
                  ? "bg-indigo-400/80"
                  : isCenterAccent
                    ? "bg-indigo-400/35"
                    : "bg-zinc-700/70"
              )}
            />
          );
        })}
      </div>
    </div>
  );
}
