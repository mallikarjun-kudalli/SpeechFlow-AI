import { Info, Cpu, Globe, Server } from "lucide-react";
import { useOutletContext } from "react-router-dom";
import type { AppOutletContext } from "../components/layout/AppShell";
import { formatTimeLabel } from "../utils/env";

export function SettingsPage() {
  const { health } = useOutletContext<AppOutletContext>();

  const healthLabel =
    health.state === "connected"
      ? "Healthy"
      : health.state === "checking"
        ? "Checking…"
        : "Offline";

  return (
    <div className="space-y-6">
      <section aria-labelledby="settings-heading">
        <h2
          id="settings-heading"
          className="text-2xl font-semibold tracking-tight text-zinc-50"
        >
          Settings
        </h2>
        <p className="mt-1.5 text-sm text-zinc-400">
          Application health and read-only server configuration details.
        </p>
      </section>

      <div
        role="note"
        className="flex items-start gap-3 rounded-xl border border-indigo-500/20 bg-indigo-500/[0.07] px-4 py-3 text-xs leading-relaxed text-indigo-200/90 sm:text-sm"
      >
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-indigo-400" aria-hidden="true" />
        <span>
          Whisper inference, WebSocket streaming intervals, and MySQL database settings
          are managed through backend environment variables in your server configuration.
        </span>
      </div>

      {/* Application Information */}
      <section
        aria-labelledby="app-info-heading"
        className="rounded-2xl border border-white/[0.08] bg-[#111319]"
      >
        <div className="flex items-center gap-2.5 border-b border-white/[0.07] px-5 py-4">
          <Server className="h-4 w-4 text-indigo-400" aria-hidden="true" />
          <h3 id="app-info-heading" className="text-sm font-semibold text-zinc-100">
            Application Information
          </h3>
        </div>

        <dl className="divide-y divide-white/[0.06] px-5 text-sm">
          <div className="flex flex-wrap items-center justify-between gap-2 py-3.5">
            <dt className="text-zinc-400">Application</dt>
            <dd className="font-medium text-zinc-100">
              {health.data?.application ?? "SpeechFlow AI"}
            </dd>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 py-3.5">
            <dt className="text-zinc-400">Version</dt>
            <dd className="font-mono text-xs text-zinc-300">0.1.0</dd>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 py-3.5">
            <dt className="text-zinc-400">Backend Health Endpoint</dt>
            <dd className="font-mono text-xs text-zinc-300">{health.endpoint}</dd>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 py-3.5">
            <dt className="text-zinc-400">Connection Status</dt>
            <dd className="flex items-center gap-3">
              <span className="text-zinc-200">{healthLabel}</span>
              <span className="text-xs tabular-nums text-zinc-500">
                Checked: {formatTimeLabel(health.lastCheckedAt)}
              </span>
            </dd>
          </div>
        </dl>
      </section>

      {/* Speech Recognition Settings Placeholder */}
      <section
        aria-labelledby="speech-settings-heading"
        className="rounded-2xl border border-white/[0.08] bg-[#111319]"
      >
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/[0.07] px-5 py-4">
          <div className="flex items-center gap-2.5">
            <Cpu className="h-4 w-4 text-indigo-400" aria-hidden="true" />
            <h3
              id="speech-settings-heading"
              className="text-sm font-semibold text-zinc-100"
            >
              Speech Recognition
            </h3>
          </div>
          <span className="rounded-full border border-white/[0.08] bg-zinc-900 px-2.5 py-0.5 text-[11px] font-medium text-zinc-400">
            Environment Configured
          </span>
        </div>

        <div className="divide-y divide-white/[0.06] px-5 text-sm">
          <div className="flex flex-col justify-between gap-2 py-4 sm:flex-row sm:items-center">
            <div>
              <p className="font-medium text-zinc-200">Whisper Model</p>
              <p className="text-xs text-zinc-500">
                Powered by faster-whisper via WHISPER_MODEL_SIZE and WHISPER_COMPUTE_TYPE.
              </p>
            </div>
            <span className="inline-flex w-fit items-center rounded-lg border border-white/[0.08] bg-zinc-900/80 px-3 py-1.5 text-xs text-zinc-300">
              Server managed
            </span>
          </div>

          <div className="flex flex-col justify-between gap-2 py-4 sm:flex-row sm:items-center">
            <div>
              <p className="font-medium text-zinc-200">Real-Time Streaming</p>
              <p className="text-xs text-zinc-500">
                Near-real-time rolling WebSocket audio capture over /api/transcriptions/ws.
              </p>
            </div>
            <span className="inline-flex w-fit items-center rounded-lg border border-white/[0.08] bg-zinc-900/80 px-3 py-1.5 text-xs text-zinc-300">
              Active
            </span>
          </div>
        </div>
      </section>

      {/* Language Preferences */}
      <section
        aria-labelledby="language-pref-heading"
        className="rounded-2xl border border-white/[0.08] bg-[#111319]"
      >
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-white/[0.07] px-5 py-4">
          <div className="flex items-center gap-2.5">
            <Globe className="h-4 w-4 text-indigo-400" aria-hidden="true" />
            <h3
              id="language-pref-heading"
              className="text-sm font-semibold text-zinc-100"
            >
              Language Preferences
            </h3>
          </div>
          <span className="rounded-full border border-white/[0.08] bg-zinc-900 px-2.5 py-0.5 text-[11px] font-medium text-zinc-400">
            Session Selection
          </span>
        </div>

        <div className="divide-y divide-white/[0.06] px-5 text-sm">
          <div className="flex flex-col justify-between gap-2 py-4 sm:flex-row sm:items-center">
            <div>
              <p className="font-medium text-zinc-200">Default Language</p>
              <p className="text-xs text-zinc-500">
                Select per-recording language directly on the New Transcription page.
              </p>
            </div>
            <span className="inline-flex w-fit items-center rounded-lg border border-white/[0.08] bg-zinc-900/80 px-3 py-1.5 text-xs text-zinc-300">
              Auto Detect
            </span>
          </div>

          <div className="flex flex-col justify-between gap-2 py-4 sm:flex-row sm:items-center">
            <div>
              <p className="font-medium text-zinc-200">Supported Languages</p>
              <p className="text-xs text-zinc-500">
                Auto Detect, English, Hindi, and Kannada.
              </p>
            </div>
            <span className="inline-flex w-fit items-center rounded-lg border border-white/[0.08] bg-zinc-900/80 px-3 py-1.5 text-xs text-zinc-400">
              4 configured
            </span>
          </div>
        </div>
      </section>
    </div>
  );
}
