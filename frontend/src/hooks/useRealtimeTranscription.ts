import { useCallback, useEffect, useRef, useState } from "react";
import type {
  LanguageCode,
  RecordingState,
  WsServerMessage,
} from "../types/transcription";
import {
  detectSupportedAudioMimeType,
  isBrowserAudioRecordingSupported,
  mapMicrophoneError,
} from "../utils/audioSupport";
import { getApiConfigurationError, getWebSocketUrl } from "../utils/env";

const DEFAULT_CHUNK_INTERVAL_MS = 1500;
const WS_CONNECT_TIMEOUT_MS = 25000;
const WAVEFORM_BAR_COUNT = 32;

function mapServerErrorMessage(errorCode: string, detail: string): string {
  switch (errorCode) {
    case "session_limit_reached":
      return "Another recording session is currently active on the server. Wait a few seconds and click Try Again.";
    case "whisper_model_unavailable":
      return "The speech recognition model is still initializing on the server. Please try again shortly.";
    default:
      return detail || "Transcription error occurred.";
  }
}
const IDLE_WAVEFORM_LEVELS: readonly number[] = [
  16, 24, 18, 32, 22, 42, 28, 52, 36, 62, 44, 72, 50, 82, 56, 68,
  54, 78, 48, 64, 38, 54, 30, 44, 24, 34, 20, 26, 18, 22, 16, 18,
];

export interface UseRealtimeTranscriptionResult {
  recordingState: RecordingState;
  elapsedSeconds: number;
  audioDurationSeconds: number | null;
  transcriptText: string;
  committedText: string;
  partialText: string;
  detectedLanguage: string | null;
  languageProbability: number | null;
  processingTimeSeconds: number | null;
  activeMimeType: string | null;
  statusMessage: string | null;
  errorMessage: string | null;
  waveformLevels: readonly number[];
  startRecording: (language: LanguageCode) => Promise<void>;
  stopRecording: () => void;
  clearTranscript: () => void;
}

export function useRealtimeTranscription(): UseRealtimeTranscriptionResult {
  const [recordingState, setRecordingState] = useState<RecordingState>("idle");
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [audioDurationSeconds, setAudioDurationSeconds] = useState<number | null>(null);
  const [transcriptText, setTranscriptText] = useState("");
  const [committedText, setCommittedText] = useState("");
  const [partialText, setPartialText] = useState("");
  const [detectedLanguage, setDetectedLanguage] = useState<string | null>(null);
  const [languageProbability, setLanguageProbability] = useState<number | null>(null);
  const [processingTimeSeconds, setProcessingTimeSeconds] = useState<number | null>(null);
  const [activeMimeType, setActiveMimeType] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [waveformLevels, setWaveformLevels] = useState<readonly number[]>(
    IDLE_WAVEFORM_LEVELS
  );

  const wsRef = useRef<WebSocket | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);
  const rafIdRef = useRef<number | null>(null);
  const timerIdRef = useRef<number | null>(null);
  const connectTimeoutIdRef = useRef<number | null>(null);
  const stateRef = useRef<RecordingState>("idle");
  const isUnmountedRef = useRef(false);

  const clearConnectTimeout = useCallback(() => {
    if (connectTimeoutIdRef.current !== null) {
      window.clearTimeout(connectTimeoutIdRef.current);
      connectTimeoutIdRef.current = null;
    }
  }, []);

  const updateRecordingState = useCallback((nextState: RecordingState) => {
    stateRef.current = nextState;
    if (!isUnmountedRef.current) {
      setRecordingState(nextState);
    }
  }, []);

  const stopAudioCaptureHardware = useCallback(() => {
    if (timerIdRef.current !== null) {
      window.clearInterval(timerIdRef.current);
      timerIdRef.current = null;
    }

    if (rafIdRef.current !== null) {
      window.cancelAnimationFrame(rafIdRef.current);
      rafIdRef.current = null;
    }

    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach((track) => track.stop());
      mediaStreamRef.current = null;
    }

    if (audioContextRef.current) {
      void audioContextRef.current.close().catch(() => {});
      audioContextRef.current = null;
    }

    if (!isUnmountedRef.current) {
      setWaveformLevels(IDLE_WAVEFORM_LEVELS);
    }
  }, []);

  const cleanupAllResources = useCallback(() => {
    clearConnectTimeout();

    const recorder = mediaRecorderRef.current;
    mediaRecorderRef.current = null;
    if (recorder && recorder.state !== "inactive") {
      recorder.ondataavailable = null;
      recorder.onstop = null;
      recorder.onerror = null;
      try {
        recorder.stop();
      } catch {
        // Ignore recorder stop errors during teardown.
      }
    }

    stopAudioCaptureHardware();

    const ws = wsRef.current;
    wsRef.current = null;
    if (ws) {
      ws.onopen = null;
      ws.onmessage = null;
      ws.onerror = null;
      ws.onclose = null;
      if (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING) {
        ws.close(1000);
      }
    }
  }, [clearConnectTimeout, stopAudioCaptureHardware]);

  useEffect(() => {
    isUnmountedRef.current = false;
    return () => {
      isUnmountedRef.current = true;
      cleanupAllResources();
    };
  }, [cleanupAllResources]);

  const startWaveformMeter = useCallback((stream: MediaStream) => {
    const AudioCtx =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext?: typeof AudioContext })
        .webkitAudioContext;
    if (!AudioCtx) {
      return;
    }

    try {
      const ctx = new AudioCtx();
      audioContextRef.current = ctx;
      if (ctx.state === "suspended") {
        void ctx.resume().catch(() => {});
      }
      const source = ctx.createMediaStreamSource(stream);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 64;
      analyser.smoothingTimeConstant = 0.75;
      source.connect(analyser);

      const frequencyData = new Uint8Array(analyser.frequencyBinCount);

      const tick = () => {
        if (isUnmountedRef.current || !audioContextRef.current) {
          return;
        }
        analyser.getByteFrequencyData(frequencyData);
        const nextBars: number[] = [];
        for (let i = 0; i < WAVEFORM_BAR_COUNT; i++) {
          const binIndex = Math.min(
            frequencyData.length - 1,
            Math.floor((i / WAVEFORM_BAR_COUNT) * frequencyData.length)
          );
          const amplitude = frequencyData[binIndex] ?? 0;
          const heightPct = Math.max(14, Math.min(96, Math.round((amplitude / 255) * 100)));
          nextBars.push(heightPct);
        }
        setWaveformLevels(nextBars);
        rafIdRef.current = window.requestAnimationFrame(tick);
      };

      rafIdRef.current = window.requestAnimationFrame(tick);
    } catch {
      // Waveform animation is progressive enhancement; keep static bars if AudioContext fails.
    }
  }, []);

  const stopRecording = useCallback(() => {
    const recorder = mediaRecorderRef.current;
    const ws = wsRef.current;

    if (!recorder && !ws) {
      return;
    }

    updateRecordingState("stopping");
    setStatusMessage("Finalizing recording and running final Whisper pass...");

    if (timerIdRef.current !== null) {
      window.clearInterval(timerIdRef.current);
      timerIdRef.current = null;
    }

    const finalizeWebSocketStop = () => {
      mediaRecorderRef.current = null;
      stopAudioCaptureHardware();
      if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify({ type: "stop" }));
        return;
      }
      cleanupAllResources();
      updateRecordingState("error");
      setStatusMessage(null);
      setErrorMessage("WebSocket connection closed before recording could be finalized.");
    };

    if (recorder && recorder.state !== "inactive") {
      recorder.onstop = finalizeWebSocketStop;
      try {
        recorder.stop();
      } catch {
        finalizeWebSocketStop();
      }
      return;
    }

    finalizeWebSocketStop();
  }, [cleanupAllResources, stopAudioCaptureHardware, updateRecordingState]);

  const startRecording = useCallback(
    async (language: LanguageCode) => {
      if (
        stateRef.current === "requesting_permission" ||
        stateRef.current === "connecting" ||
        stateRef.current === "recording" ||
        stateRef.current === "stopping" ||
        stateRef.current === "processing"
      ) {
        return;
      }

      cleanupAllResources();

      if (!isBrowserAudioRecordingSupported()) {
        updateRecordingState("error");
        setErrorMessage(
          "This browser does not support live audio recording (MediaDevices / MediaRecorder)."
        );
        return;
      }

      setErrorMessage(null);
      setStatusMessage("Requesting microphone access...");
      setAudioDurationSeconds(null);
      setTranscriptText("");
      setCommittedText("");
      setPartialText("");
      setDetectedLanguage(null);
      setLanguageProbability(null);
      setProcessingTimeSeconds(null);
      setElapsedSeconds(0);
      updateRecordingState("requesting_permission");

      let stream: MediaStream;
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          audio: {
            echoCancellation: true,
            noiseSuppression: true,
          },
        });
      } catch (err) {
        updateRecordingState("error");
        setStatusMessage(null);
        setErrorMessage(mapMicrophoneError(err));
        return;
      }

      if (isUnmountedRef.current) {
        stream.getTracks().forEach((track) => track.stop());
        return;
      }

      mediaStreamRef.current = stream;
      const wsConfigError = getApiConfigurationError();
      if (wsConfigError) {
        cleanupAllResources();
        updateRecordingState("error");
        setStatusMessage(null);
        setErrorMessage(wsConfigError);
        return;
      }

      const preferredMime = detectSupportedAudioMimeType();
      setActiveMimeType(preferredMime || "browser-default");
      updateRecordingState("connecting");
      setStatusMessage("Connecting to transcription service...");

      const wsUrl = getWebSocketUrl("/api/transcriptions/ws");
      const ws = new WebSocket(wsUrl);
      ws.binaryType = "arraybuffer";
      wsRef.current = ws;

      connectTimeoutIdRef.current = window.setTimeout(() => {
        if (isUnmountedRef.current || wsRef.current !== ws) {
          return;
        }
        cleanupAllResources();
        updateRecordingState("error");
        setStatusMessage(null);
        setErrorMessage(
          "Timed out connecting to the speech recognition server (it may be waking up). Please try again."
        );
      }, WS_CONNECT_TIMEOUT_MS);

      ws.onopen = () => {
        if (isUnmountedRef.current || wsRef.current !== ws) {
          ws.close(1000);
          return;
        }
        ws.send(
          JSON.stringify({
            type: "start",
            language,
            mime_type: preferredMime || undefined,
          })
        );
      };

      ws.onmessage = (event) => {
        if (isUnmountedRef.current || wsRef.current !== ws || typeof event.data !== "string") {
          return;
        }

        let message: WsServerMessage;
        try {
          message = JSON.parse(event.data) as WsServerMessage;
        } catch {
          return;
        }

        switch (message.type) {
          case "ready": {
            clearConnectTimeout();
            const actualMime = message.mime_type || preferredMime;
            setActiveMimeType(actualMime || "audio/webm");

            try {
              const recorderOptions = preferredMime
                ? { mimeType: preferredMime }
                : undefined;
              const recorder = new MediaRecorder(stream, recorderOptions);
              mediaRecorderRef.current = recorder;
              if (recorder.mimeType) {
                setActiveMimeType(recorder.mimeType);
              }

              recorder.ondataavailable = (audioEvent: BlobEvent) => {
                if (
                  audioEvent.data &&
                  audioEvent.data.size > 0 &&
                  ws.readyState === WebSocket.OPEN
                ) {
                  ws.send(audioEvent.data);
                }
              };

              recorder.onerror = () => {
                cleanupAllResources();
                updateRecordingState("error");
                setStatusMessage(null);
                setErrorMessage("Browser audio recorder encountered an unexpected error.");
              };

              const chunkMs = message.chunk_interval_ms || DEFAULT_CHUNK_INTERVAL_MS;
              recorder.start(chunkMs);
              startWaveformMeter(stream);
              updateRecordingState("recording");
              setStatusMessage("Listening and streaming audio chunks...");

              const startedAt = Date.now();
              timerIdRef.current = window.setInterval(() => {
                setElapsedSeconds(Math.floor((Date.now() - startedAt) / 1000));
              }, 1000);
            } catch (recError) {
              cleanupAllResources();
              updateRecordingState("error");
              setStatusMessage(null);
              setErrorMessage(mapMicrophoneError(recError));
            }
            break;
          }

          case "status": {
            setStatusMessage(message.message);
            if (message.status === "processing") {
              updateRecordingState("processing");
            } else if (message.status === "stopping") {
              if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
                mediaRecorderRef.current.stop();
              }
              stopAudioCaptureHardware();
              updateRecordingState("stopping");
            }
            break;
          }

          case "partial_transcript": {
            setTranscriptText(message.text);
            setCommittedText(message.committed_text);
            setPartialText(message.partial_text);
            setDetectedLanguage(message.detected_language);
            setLanguageProbability(message.language_probability);
            setProcessingTimeSeconds(message.processing_time_seconds);
            break;
          }

          case "final_transcript": {
            setTranscriptText(message.text);
            setCommittedText(message.text);
            setPartialText("");
            setDetectedLanguage(message.detected_language);
            setLanguageProbability(message.language_probability);
            setAudioDurationSeconds(message.duration_seconds);
            setProcessingTimeSeconds(message.processing_time_seconds);
            setStatusMessage(
              message.text
                ? "Transcription complete."
                : "No intelligible speech detected in this recording."
            );
            cleanupAllResources();
            updateRecordingState("completed");
            break;
          }

          case "error": {
            cleanupAllResources();
            updateRecordingState("error");
            setStatusMessage(null);
            setErrorMessage(mapServerErrorMessage(message.error_code, message.detail));
            break;
          }
        }
      };

      ws.onerror = () => {
        if (isUnmountedRef.current || wsRef.current !== ws) {
          return;
        }
        cleanupAllResources();
        updateRecordingState("error");
        setStatusMessage(null);
        setErrorMessage(
          "Could not connect to the SpeechFlow AI WebSocket server. Confirm the backend is running."
        );
      };

      ws.onclose = (closeEvent) => {
        if (isUnmountedRef.current || wsRef.current !== ws) {
          return;
        }
        clearConnectTimeout();
        const current = stateRef.current;
        if (
          current === "connecting" ||
          current === "recording" ||
          current === "stopping" ||
          current === "processing"
        ) {
          cleanupAllResources();
          updateRecordingState("error");
          setStatusMessage(null);
          setErrorMessage(
            closeEvent.reason ||
              "WebSocket connection closed unexpectedly before transcription completed."
          );
        }
      };
    },
    [
      cleanupAllResources,
      clearConnectTimeout,
      startWaveformMeter,
      stopAudioCaptureHardware,
      updateRecordingState,
    ]
  );

  const clearTranscript = useCallback(() => {
    setAudioDurationSeconds(null);
    setTranscriptText("");
    setCommittedText("");
    setPartialText("");
    setDetectedLanguage(null);
    setLanguageProbability(null);
    setProcessingTimeSeconds(null);
    setStatusMessage(null);
    setErrorMessage(null);
    setElapsedSeconds(0);
    if (stateRef.current === "completed" || stateRef.current === "error") {
      updateRecordingState("idle");
    }
  }, [updateRecordingState]);

  return {
    recordingState,
    elapsedSeconds,
    audioDurationSeconds,
    transcriptText,
    committedText,
    partialText,
    detectedLanguage,
    languageProbability,
    processingTimeSeconds,
    activeMimeType,
    statusMessage,
    errorMessage,
    waveformLevels,
    startRecording,
    stopRecording,
    clearTranscript,
  };
}
