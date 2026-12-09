import { useCallback, useEffect, useRef, useState } from "react";
import { fetchHealthStatus, getHealthEndpointUrl } from "../services/healthService";
import type { HealthCheckSnapshot } from "../types/health";

export interface UseHealthCheckResult extends HealthCheckSnapshot {
  refresh: () => void;
}

/**
 * Manage backend health check state cleanly across mount and manual refreshes.
 */
export function useHealthCheck(): UseHealthCheckResult {
  const endpoint = getHealthEndpointUrl();
  const activeControllerRef = useRef<AbortController | null>(null);

  const [snapshot, setSnapshot] = useState<HealthCheckSnapshot>({
    state: "checking",
    data: null,
    errorMessage: null,
    lastCheckedAt: null,
    endpoint,
  });

  const runCheck = useCallback(async () => {
    activeControllerRef.current?.abort();
    const controller = new AbortController();
    activeControllerRef.current = controller;

    setSnapshot((previous) => ({
      ...previous,
      state: "checking",
      errorMessage: null,
      endpoint,
    }));

    try {
      const data = await fetchHealthStatus(controller.signal);
      if (controller.signal.aborted) {
        return;
      }

      setSnapshot({
        state: "connected",
        data,
        errorMessage: null,
        lastCheckedAt: new Date(),
        endpoint,
      });
    } catch (error) {
      if (controller.signal.aborted) {
        return;
      }

      const message =
        error instanceof Error
          ? error.message
          : "Unable to reach the backend health endpoint.";

      setSnapshot({
        state: "unreachable",
        data: null,
        errorMessage: message,
        lastCheckedAt: new Date(),
        endpoint,
      });
    }
  }, [endpoint]);

  useEffect(() => {
    void runCheck();
    return () => {
      activeControllerRef.current?.abort();
    };
  }, [runCheck]);

  const refresh = useCallback(() => {
    void runCheck();
  }, [runCheck]);

  return {
    ...snapshot,
    refresh,
  };
}
