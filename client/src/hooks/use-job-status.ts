import { useEffect, useState } from "react";
import type { JobStatusResponse } from "@/lib/api-types";
import { buildAuthHeaders } from "@/lib/auth-token";

type JobTerminalStatus = "succeeded" | "failed";

function isTerminalStatus(status: string): status is JobTerminalStatus {
  return status === "succeeded" || status === "failed";
}

export function useJobStatus(jobId: string | null) {
  const [job, setJob] = useState<JobStatusResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isPolling, setIsPolling] = useState(false);

  useEffect(() => {
    if (!jobId) {
      setJob(null);
      setError(null);
      setIsPolling(false);
      return;
    }

    let isActive = true;
    let inFlight = false;
    let intervalId: ReturnType<typeof setInterval> | null = null;

    const stopPolling = () => {
      if (intervalId) {
        clearInterval(intervalId);
        intervalId = null;
      }
      setIsPolling(false);
    };

    const poll = async () => {
      if (inFlight || !isActive) return;
      inFlight = true;

      try {
        const response = await fetch(`/api/v1/jobs/${jobId}`, {
          headers: buildAuthHeaders(),
        });
        if (!response.ok) {
          throw new Error(`Failed to fetch job status (${response.status})`);
        }

        const payload = (await response.json()) as JobStatusResponse;
        if (!isActive) return;

        setJob(payload);
        setError(null);

        // Stop polling as soon as we hit a terminal state.
        if (isTerminalStatus(payload.status)) {
          stopPolling();
        } else {
          setIsPolling(true);
        }
      } catch (err) {
        if (!isActive) return;
        setError(err instanceof Error ? err.message : "Failed to fetch job status");
        stopPolling();
      } finally {
        inFlight = false;
      }
    };

    poll();
    intervalId = setInterval(poll, 800);
    setIsPolling(true);

    return () => {
      isActive = false;
      if (intervalId) clearInterval(intervalId);
    };
  }, [jobId]);

  return {
    job,
    error,
    isPolling,
  };
}
