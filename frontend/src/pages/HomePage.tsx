import { useCallback, useEffect, useRef, useState } from "react";
import { LanguageSelector } from "../components/recording/LanguageSelector";
import { RecordingPanel } from "../components/recording/RecordingPanel";
import {
  TranscriptionPanel,
  type SaveStatus,
} from "../components/transcription/TranscriptionPanel";
import { useRealtimeTranscription } from "../hooks/useRealtimeTranscription";
import { createTranscription } from "../services/transcriptionService";
import type { LanguageCode, TranscriptionRecord } from "../types/transcription";
import { buildDefaultTranscriptionTitle } from "../utils/format";

export function HomePage() {
  const [selectedLanguage, setSelectedLanguage] = useState<LanguageCode>("auto");
  const [title, setTitle] = useState("");
  const [saveStatus, setSaveStatus] = useState<SaveStatus>("idle");
  const [saveError, setSaveError] = useState<string | null>(null);
  const [savedRecord, setSavedRecord] = useState<TranscriptionRecord | null>(null);

  const hasInitializedTitleRef = useRef(false);
  const inFlightSaveRef = useRef(false);

  const {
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
  } = useRealtimeTranscription();

  const isSessionActive =
    recordingState === "requesting_permission" ||
    recordingState === "connecting" ||
    recordingState === "recording" ||
    recordingState === "processing" ||
    recordingState === "stopping";

  useEffect(() => {
    if (
      recordingState === "completed" &&
      transcriptText.trim().length > 0 &&
      !hasInitializedTitleRef.current
    ) {
      const effectiveLanguage =
        detectedLanguage && detectedLanguage !== "unknown"
          ? detectedLanguage
          : selectedLanguage;
      setTitle(buildDefaultTranscriptionTitle(effectiveLanguage));
      hasInitializedTitleRef.current = true;
    }
  }, [detectedLanguage, recordingState, selectedLanguage, transcriptText]);

  const resetSaveState = useCallback(() => {
    hasInitializedTitleRef.current = false;
    inFlightSaveRef.current = false;
    setTitle("");
    setSaveStatus("idle");
    setSaveError(null);
    setSavedRecord(null);
  }, []);

  const handleStartRecording = useCallback(() => {
    resetSaveState();
    void startRecording(selectedLanguage);
  }, [resetSaveState, selectedLanguage, startRecording]);

  const handleClearTranscript = useCallback(() => {
    resetSaveState();
    clearTranscript();
  }, [clearTranscript, resetSaveState]);

  const handleTitleChange = useCallback(
    (value: string) => {
      setTitle(value);
      if (saveStatus === "error" && value.trim()) {
        setSaveError(null);
        setSaveStatus("idle");
      }
    },
    [saveStatus]
  );

  const handleSaveTranscription = useCallback(async () => {
    if (
      inFlightSaveRef.current ||
      savedRecord !== null ||
      recordingState !== "completed"
    ) {
      return;
    }

    const cleanedText = transcriptText.trim();
    if (!cleanedText) {
      setSaveStatus("error");
      setSaveError("Cannot save an empty transcript or recording with no speech.");
      return;
    }

    const cleanedTitle = title.trim();
    if (!cleanedTitle) {
      setSaveStatus("error");
      setSaveError("Please enter a title before saving.");
      return;
    }

    const effectiveLanguage =
      detectedLanguage && detectedLanguage !== "unknown"
        ? detectedLanguage
        : selectedLanguage;

    const effectiveDuration =
      audioDurationSeconds !== null && audioDurationSeconds >= 0
        ? Number(audioDurationSeconds.toFixed(2))
        : elapsedSeconds;

    inFlightSaveRef.current = true;
    setSaveStatus("saving");
    setSaveError(null);

    try {
      const created = await createTranscription({
        title: cleanedTitle,
        transcription_text: cleanedText,
        language: effectiveLanguage,
        duration_seconds: effectiveDuration,
      });
      setSavedRecord(created);
      setSaveStatus("saved");
    } catch (error) {
      const message =
        error instanceof Error
          ? error.message
          : "Unable to save transcription right now. Please try again.";
      setSaveStatus("error");
      setSaveError(message);
    } finally {
      inFlightSaveRef.current = false;
    }
  }, [
    audioDurationSeconds,
    detectedLanguage,
    elapsedSeconds,
    recordingState,
    savedRecord,
    selectedLanguage,
    title,
    transcriptText,
  ]);

  return (
    <div className="space-y-6">
      {/* A. Welcome section */}
      <section aria-labelledby="welcome-heading" className="max-w-2xl">
        <h2
          id="welcome-heading"
          className="text-2xl font-semibold tracking-tight text-zinc-50 sm:text-[28px]"
        >
          Turn your voice into text.
        </h2>
        <p className="mt-2 text-sm leading-relaxed text-zinc-400 sm:text-base">
          Capture, transcribe and organize conversations across languages.
        </p>
      </section>

      {/* C. Language selection */}
      <LanguageSelector
        selectedLanguage={selectedLanguage}
        onSelectLanguage={setSelectedLanguage}
        disabled={isSessionActive}
      />

      {/* B. Recording panel & D/E. Transcription display + save action */}
      <div className="grid grid-cols-1 items-stretch gap-6 xl:grid-cols-12">
        <div className="xl:col-span-5">
          <RecordingPanel
            recordingState={recordingState}
            elapsedSeconds={elapsedSeconds}
            activeMimeType={activeMimeType}
            statusMessage={statusMessage}
            errorMessage={errorMessage}
            waveformLevels={waveformLevels}
            onStartRecording={handleStartRecording}
            onStopRecording={stopRecording}
          />
        </div>
        <div className="flex xl:col-span-7 [&>section]:w-full">
          <TranscriptionPanel
            selectedLanguage={selectedLanguage}
            recordingState={recordingState}
            transcriptText={transcriptText}
            committedText={committedText}
            partialText={partialText}
            detectedLanguage={detectedLanguage}
            languageProbability={languageProbability}
            processingTimeSeconds={processingTimeSeconds}
            title={title}
            saveStatus={saveStatus}
            saveError={saveError}
            savedRecord={savedRecord}
            onTitleChange={handleTitleChange}
            onSaveTranscription={() => void handleSaveTranscription()}
            onClearTranscript={handleClearTranscript}
          />
        </div>
      </div>
    </div>
  );
}
