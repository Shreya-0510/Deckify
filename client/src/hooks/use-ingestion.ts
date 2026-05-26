import { useQuery } from "@tanstack/react-query";
import { api } from "@shared/routes";
import { buildAuthHeaders } from "@/lib/auth-token";
import { readIngestionTaskLogs } from "@/lib/ingestion-task-log";

export type IngestionLogItem = {
  id: string;
  taskId?: string;
  task_id?: string;
  timestamp?: string | null;
  started_at?: string | null;
  finished_at?: string | null;
  sourceEmail?: string;
  provider?: string;
  account_id?: string;
  source?: string;
  status?: string;
  errorMessage?: string | null;
  error?: string | null;
  result?: unknown;
};

function normalizeLogItem(input: unknown): IngestionLogItem {
  if (!input || typeof input !== "object") {
    return {
      id: crypto.randomUUID(),
    };
  }

  const record = input as Record<string, unknown>;
  const taskIdRaw = record.taskId ?? record.task_id;
  const timestamp =
    typeof record.timestamp === "string"
      ? record.timestamp
      : typeof record.started_at === "string"
        ? record.started_at
        : typeof record.finished_at === "string"
          ? record.finished_at
          : null;

  const idRaw = record.id;
  const id =
    typeof idRaw === "string" || typeof idRaw === "number"
      ? String(idRaw)
      : typeof taskIdRaw === "string" && taskIdRaw.trim()
        ? `${taskIdRaw}-${timestamp ?? ""}`
        : crypto.randomUUID();

  return {
    id,
    taskId: typeof taskIdRaw === "string" ? taskIdRaw : undefined,
    task_id: typeof taskIdRaw === "string" ? taskIdRaw : undefined,
    timestamp,
    started_at: typeof record.started_at === "string" ? record.started_at : null,
    finished_at: typeof record.finished_at === "string" ? record.finished_at : null,
    sourceEmail:
      typeof record.sourceEmail === "string"
        ? record.sourceEmail
        : typeof record.source === "string"
          ? record.source
          : undefined,
    provider: typeof record.provider === "string" ? record.provider : undefined,
    account_id: typeof record.account_id === "string" ? record.account_id : undefined,
    source: typeof record.source === "string" ? record.source : undefined,
    status: typeof record.status === "string" ? record.status : undefined,
    errorMessage:
      typeof record.errorMessage === "string"
        ? record.errorMessage
        : typeof record.error === "string"
          ? record.error
          : null,
    error: typeof record.error === "string" ? record.error : null,
    result: record.result,
  };
}

function normalizeEmailToLogItem(input: unknown): IngestionLogItem | null {
  if (!input || typeof input !== "object") {
    return null;
  }

  const record = input as Record<string, unknown>;
  const idRaw = record.id;
  if ((typeof idRaw !== "string" && typeof idRaw !== "number") || !String(idRaw).trim()) {
    return null;
  }

  const ingestedAt = typeof record.ingested_at === "string" ? record.ingested_at : null;
  const sender = typeof record.sender === "string" ? record.sender : undefined;

  return {
    id: String(idRaw),
    timestamp: ingestedAt,
    started_at: ingestedAt,
    finished_at: ingestedAt,
    sourceEmail: sender,
    source: sender,
    status: "SUCCESS",
    errorMessage: null,
    error: null,
  };
}

export function useIngestionLogs() {
  return useQuery({
    queryKey: ["ingestion-logs"],
    queryFn: async (): Promise<IngestionLogItem[]> => {
      const res = await fetch("/api/v1/emails", {
        headers: buildAuthHeaders(),
      });
      if (!res.ok) throw new Error("Failed to fetch ingestion logs");

      const payload = await res.json().catch(() => []);
      const serverRows = Array.isArray(payload)
        ? payload
            .map(normalizeEmailToLogItem)
            .filter((item): item is IngestionLogItem => Boolean(item))
        : [];

      const taskRows = readIngestionTaskLogs().map(normalizeLogItem);

      const dedupedByTask = new Set<string>();
      const merged = [...taskRows, ...serverRows].filter((row) => {
        const taskId = row.task_id ?? row.taskId;
        if (!taskId) {
          return true;
        }
        if (dedupedByTask.has(taskId)) {
          return false;
        }
        dedupedByTask.add(taskId);
        return true;
      });

      return merged.sort((a, b) => {
        const aHasTaskId = Boolean(a.task_id ?? a.taskId);
        const bHasTaskId = Boolean(b.task_id ?? b.taskId);
        if (aHasTaskId !== bHasTaskId) {
          return aHasTaskId ? -1 : 1;
        }

        const ta = Date.parse(a.finished_at ?? a.started_at ?? a.timestamp ?? "");
        const tb = Date.parse(b.finished_at ?? b.started_at ?? b.timestamp ?? "");
        const av = Number.isNaN(ta) ? 0 : ta;
        const bv = Number.isNaN(tb) ? 0 : tb;
        return bv - av;
      });
    },
    refetchInterval: 5000, // Poll every 5 seconds for status updates
  });
}

export function useUpdates() {
  return useQuery({
    queryKey: [api.updates.list.path],
    queryFn: async () => {
      const res = await fetch(api.updates.list.path, { credentials: "include" });
      if (!res.ok) throw new Error("Failed to fetch updates");
      return api.updates.list.responses[200].parse(await res.json());
    },
  });
}
