import type { HealthResponse } from "../types/health";
import { getApiBaseUrl, getApiConfigurationError } from "../utils/env";

export const HEALTH_ENDPOINT_PATH = "/api/health";

function isHealthResponse(payload: unknown): payload is HealthResponse {
  if (typeof payload !== "object" || payload === null) {
    return false;
  }

  const candidate = payload as Record<string, unknown>;
  return (
    candidate.status === "healthy" &&
    typeof candidate.application === "string" &&
    candidate.application.length > 0
  );
}

/**
 * Resolve the full URL used to check backend health.
 */
export function getHealthEndpointUrl(): string {
  return `${getApiBaseUrl()}${HEALTH_ENDPOINT_PATH}`;
}

/**
 * Query the FastAPI backend health endpoint.
 */
export async function fetchHealthStatus(signal?: AbortSignal): Promise<HealthResponse> {
  const configError = getApiConfigurationError();
  if (configError) {
    throw new Error(configError);
  }

  const endpoint = getHealthEndpointUrl();
  const response = await fetch(endpoint, {
    method: "GET",
    headers: {
      Accept: "application/json",
    },
    signal,
  });

  if (!response.ok) {
    throw new Error(`Health check failed with HTTP ${response.status}`);
  }

  const data: unknown = await response.json();
  if (!isHealthResponse(data)) {
    throw new Error("Received an unexpected health response format from backend.");
  }

  return data;
}
