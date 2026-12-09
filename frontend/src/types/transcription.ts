export type LanguageCode = "auto" | "en" | "hi" | "kn";

export interface LanguageOption {
  code: LanguageCode;
  label: string;
  nativeLabel: string;
  description: string;
}

export type RecordingState =
  | "idle"
  | "requesting_permission"
  | "connecting"
  | "recording"
  | "processing"
  | "stopping"
  | "completed"
  | "error";

export interface TranscriptionRecord {
  id: string;
  title: string;
  transcription_text: string;
  language: string;
  duration_seconds: number;
  created_at: string;
  updated_at: string;
}

export interface TranscriptionListResponse {
  items: TranscriptionRecord[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface CreateTranscriptionPayload {
  title: string;
  transcription_text: string;
  language: string;
  duration_seconds: number;
}

export interface UpdateTranscriptionPayload {
  title: string;
  transcription_text: string;
  language?: string;
  duration_seconds?: number;
}

export interface ListTranscriptionsParams {
  page?: number;
  page_size?: number;
  search?: string;
  language?: string;
}

export type LanguageFilterValue = "all" | LanguageCode;

export interface WsStartMessage {
  type: "start";
  language: LanguageCode;
  mime_type?: string;
}

export interface WsStopMessage {
  type: "stop";
}

export interface WsReadyMessage {
  type: "ready";
  session_id: string;
  language: string;
  mime_type: string;
  chunk_interval_ms: number;
  max_duration_seconds: number;
}

export interface WsStatusMessage {
  type: "status";
  session_id: string;
  status: "recording" | "processing" | "stopping" | "completed";
  message: string;
}

export interface WsPartialTranscriptMessage {
  type: "partial_transcript";
  session_id: string;
  text: string;
  committed_text: string;
  partial_text: string;
  detected_language: string;
  language_probability: number;
  duration_seconds: number;
  processing_time_seconds: number;
}

export interface WsFinalTranscriptMessage {
  type: "final_transcript";
  session_id: string;
  text: string;
  detected_language: string;
  language_probability: number;
  duration_seconds: number;
  processing_time_seconds: number;
}

export interface WsErrorMessage {
  type: "error";
  session_id?: string | null;
  error_code: string;
  detail: string;
}

export type WsServerMessage =
  | WsReadyMessage
  | WsStatusMessage
  | WsPartialTranscriptMessage
  | WsFinalTranscriptMessage
  | WsErrorMessage;

export const SUPPORTED_LANGUAGES: readonly LanguageOption[] = [
  {
    code: "auto",
    label: "Auto Detect",
    nativeLabel: "Automatic",
    description: "Automatic language detection",
  },
  {
    code: "en",
    label: "English",
    nativeLabel: "English",
    description: "Transcribe spoken English",
  },
  {
    code: "hi",
    label: "Hindi",
    nativeLabel: "हिन्दी",
    description: "Transcribe spoken Hindi",
  },
  {
    code: "kn",
    label: "Kannada",
    nativeLabel: "ಕನ್ನಡ",
    description: "Transcribe spoken Kannada",
  },
] as const;
