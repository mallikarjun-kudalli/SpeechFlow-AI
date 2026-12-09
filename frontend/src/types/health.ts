export type HealthStatusValue = "healthy";

export interface HealthResponse {
  status: HealthStatusValue;
  application: string;
}

export type BackendConnectionState = "checking" | "connected" | "unreachable";

export interface HealthCheckSnapshot {
  state: BackendConnectionState;
  data: HealthResponse | null;
  errorMessage: string | null;
  lastCheckedAt: Date | null;
  endpoint: string;
}
