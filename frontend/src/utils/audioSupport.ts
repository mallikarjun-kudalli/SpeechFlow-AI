const PREFERRED_MIME_TYPES = [
  "audio/webm;codecs=opus",
  "audio/webm",
  "audio/ogg;codecs=opus",
  "audio/mp4",
  "audio/mp4;codecs=mp4a.40.2",
] as const;

/**
 * Check whether the current browser supports microphone capture and MediaRecorder.
 */
export function isBrowserAudioRecordingSupported(): boolean {
  return (
    typeof window !== "undefined" &&
    typeof navigator !== "undefined" &&
    typeof navigator.mediaDevices?.getUserMedia === "function" &&
    typeof MediaRecorder !== "undefined"
  );
}

/**
 * Detect the best supported MediaRecorder audio MIME type for the current browser.
 */
export function detectSupportedAudioMimeType(): string {
  if (typeof MediaRecorder === "undefined" || typeof MediaRecorder.isTypeSupported !== "function") {
    return "";
  }

  for (const candidate of PREFERRED_MIME_TYPES) {
    if (MediaRecorder.isTypeSupported(candidate)) {
      return candidate;
    }
  }

  return "";
}

/**
 * Map browser getUserMedia / MediaRecorder exceptions to clear user-facing guidance.
 */
export function mapMicrophoneError(error: unknown): string {
  if (error instanceof DOMException) {
    switch (error.name) {
      case "NotAllowedError":
      case "PermissionDeniedError":
        return "Microphone permission was denied. Allow microphone access in your browser settings and try again.";
      case "NotFoundError":
      case "DevicesNotFoundError":
        return "No microphone was detected on this device. Connect a microphone and try again.";
      case "NotReadableError":
      case "TrackStartError":
        return "Your microphone is currently in use by another application or could not be accessed.";
      case "SecurityError":
        return "Microphone access requires a secure browser context (HTTPS or localhost).";
      case "OverconstrainedError":
        return "No compatible microphone configuration was found on this device.";
      default:
        return error.message || "Unable to access your microphone.";
    }
  }

  if (error instanceof Error && error.message) {
    return error.message;
  }

  return "Unable to start microphone recording.";
}
