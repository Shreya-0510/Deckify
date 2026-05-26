import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { buildAuthHeaders } from "@/lib/auth-token";
import { upsertIngestionTaskLog } from "@/lib/ingestion-task-log";

type IngestionStatus = "PENDING" | "STARTED" | "SUCCESS" | "FAILURE";

type IngestionTaskStatusResponse = {
  task_id: string;
  status: IngestionStatus;
  result: unknown | null;
  error: string | null;
  started_at: string | null;
  finished_at: string | null;
};

const TERMINAL_STATUSES = new Set<IngestionStatus>(["SUCCESS", "FAILURE"]);

export function useEmailIngestionStatus(taskId: string, refreshKey = 0) {
  const [status, setStatus] = useState<IngestionStatus>("PENDING");
  const [result, setResult] = useState<unknown | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [startedAt, setStartedAt] = useState<string | null>(null);
  const [finishedAt, setFinishedAt] = useState<string | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);
  const [isPolling, setIsPolling] = useState(true);

  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const stopPolling = useCallback(() => {
    if (intervalRef.current) {
      clearInterval(intervalRef.current);
      intervalRef.current = null;
    }
    setIsPolling(false);
  }, []);

  const fetchStatus = useCallback(async () => {
    if (!taskId) {
      stopPolling();
      return;
    }

    try {
      const response = await fetch(`/api/v1/emails/ingest/${taskId}`, {
        headers: buildAuthHeaders(),
      });

      if (!response.ok) {
        throw new Error(`Failed to fetch status (${response.status})`);
      }

      const payload = (await response.json()) as IngestionTaskStatusResponse;

      setStatus(payload.status || "PENDING");
      setResult(payload.result ?? null);
      setError(payload.error ?? null);
      setStartedAt(payload.started_at ?? null);
      setFinishedAt(payload.finished_at ?? null);
      setApiError(null);

      upsertIngestionTaskLog(taskId, {
        status: payload.status,
        result: payload.result,
        error: payload.error,
        started_at: payload.started_at,
        finished_at: payload.finished_at,
      });

      if (TERMINAL_STATUSES.has(payload.status)) {
        stopPolling();
      } else {
        setIsPolling(true);
      }
    } catch (err) {
      setApiError(err instanceof Error ? err.message : "Failed to fetch ingestion status");
    }
  }, [taskId, stopPolling]);

  useEffect(() => {
    setStatus("PENDING");
    setResult(null);
    setError(null);
    setStartedAt(null);
    setFinishedAt(null);
    setApiError(null);
    setIsPolling(true);

    if (!taskId) {
      stopPolling();
      return;
    }

    void fetchStatus();

    intervalRef.current = setInterval(() => {
      void fetchStatus();
    }, 1000);

    return () => {
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
        intervalRef.current = null;
      }
    };
  }, [taskId, refreshKey, fetchStatus, stopPolling]);

  const value = useMemo(
    () => ({
      status,
      result,
      error,
      startedAt,
      finishedAt,
      isPolling,
      apiError,
      refresh: fetchStatus,
    }),
    [status, result, error, startedAt, finishedAt, isPolling, apiError, fetchStatus],
  );

  return value;
}
