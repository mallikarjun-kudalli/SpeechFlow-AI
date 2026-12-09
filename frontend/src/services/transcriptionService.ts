import type {
  CreateTranscriptionPayload,
  TranscriptionListResponse,
  TranscriptionRecord,
  UpdateTranscriptionPayload,
  ListTranscriptionsParams,
} from "../types/transcription";
import { getApiBaseUrl, getApiConfigurationError } from "../utils/env";

interface BackendErrorItem {
  location?: string;
  message?: string;
  type?: string;
}

interface BackendErrorResponse {
  detail?: string;
  error_code?: string;
  status_code?: number;
  errors?: BackendErrorItem[];
}

export class TranscriptionApiError extends Error {
  readonly statusCode: number;
  readonly errorCode?: string;

  constructor(message: string, statusCode: number, errorCode?: string) {
    super(message);
    this.name = "TranscriptionApiError";
    this.statusCode = statusCode;
    this.errorCode = errorCode;
  }
}

function buildTranscriptionsUrl(path = ""): string {
  return `${getApiBaseUrl()}/api/transcriptions${path}`;
}

async function parseErrorResponse(response: Response): Promise<TranscriptionApiError> {
  const fallbackMessage =
    response.status === 503
      ? "Database service is currently unavailable. Please check the backend connection and try again."
      : `Request failed with status ${response.status}.`;

  try {
    const contentType = response.headers.get("content-type") ?? "";
    if (!contentType.includes("application/json")) {
      return new TranscriptionApiError(fallbackMessage, response.status);
    }

    const payload = (await response.json()) as BackendErrorResponse;
    const firstFieldError = payload.errors?.[0]?.message;
    const message =
      firstFieldError ||
      (typeof payload.detail === "string" && payload.detail.trim()
        ? payload.detail.trim()
        : fallbackMessage);

    return new TranscriptionApiError(message, response.status, payload.error_code);
  } catch {
    return new TranscriptionApiError(fallbackMessage, response.status);
  }
}

async function requestJson<T>(
  url: string,
  init: RequestInit
): Promise<T> {
  const configError = getApiConfigurationError();
  if (configError) {
    throw new TranscriptionApiError(configError, 0, "configuration_error");
  }

  let response: Response;
  try {
    response = await fetch(url, init);
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw error;
    }
    throw new TranscriptionApiError(
      "Unable to reach the SpeechFlow AI backend. Verify the API server is running and try again.",
      0,
      "network_error"
    );
  }

  if (!response.ok) {
    throw await parseErrorResponse(response);
  }

  return (await response.json()) as T;
}

export async function createTranscription(
  payload: CreateTranscriptionPayload,
  signal?: AbortSignal
): Promise<TranscriptionRecord> {
  return requestJson<TranscriptionRecord>(buildTranscriptionsUrl(), {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
    },
    body: JSON.stringify(payload),
    signal,
  });
}

export async function listTranscriptions(
  params: ListTranscriptionsParams = {},
  signal?: AbortSignal
): Promise<TranscriptionListResponse> {
  const searchParams = new URLSearchParams();

  if (params.page !== undefined) {
    searchParams.set("page", String(params.page));
  }
  if (params.page_size !== undefined) {
    searchParams.set("page_size", String(params.page_size));
  }
  if (params.search && params.search.trim()) {
    searchParams.set("search", params.search.trim());
  }
  if (params.language && params.language.trim() && params.language !== "all") {
    searchParams.set("language", params.language.trim());
  }

  const queryString = searchParams.toString();
  const url = queryString
    ? `${buildTranscriptionsUrl()}?${queryString}`
    : buildTranscriptionsUrl();

  return requestJson<TranscriptionListResponse>(url, {
    method: "GET",
    headers: {
      Accept: "application/json",
    },
    signal,
  });
}

export async function getTranscriptionById(
  id: string,
  signal?: AbortSignal
): Promise<TranscriptionRecord> {
  return requestJson<TranscriptionRecord>(
    buildTranscriptionsUrl(`/${encodeURIComponent(id)}`),
    {
      method: "GET",
      headers: {
        Accept: "application/json",
      },
      signal,
    }
  );
}

export async function updateTranscription(
  id: string,
  payload: UpdateTranscriptionPayload,
  signal?: AbortSignal
): Promise<TranscriptionRecord> {
  return requestJson<TranscriptionRecord>(
    buildTranscriptionsUrl(`/${encodeURIComponent(id)}`),
    {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
      },
      body: JSON.stringify(payload),
      signal,
    }
  );
}

export async function deleteTranscription(
  id: string,
  signal?: AbortSignal
): Promise<void> {
  const configError = getApiConfigurationError();
  if (configError) {
    throw new TranscriptionApiError(configError, 0, "configuration_error");
  }

  let response: Response;
  try {
    response = await fetch(buildTranscriptionsUrl(`/${encodeURIComponent(id)}`), {
      method: "DELETE",
      headers: {
        Accept: "application/json",
      },
      signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw error;
    }
    throw new TranscriptionApiError(
      "Unable to reach the SpeechFlow AI backend. Verify the API server is running and try again.",
      0,
      "network_error"
    );
  }

  if (!response.ok) {
    throw await parseErrorResponse(response);
  }
}
