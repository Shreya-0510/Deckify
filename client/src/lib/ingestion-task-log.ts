export const INGESTION_TASK_LOGS_KEY = "deckify_ingestion_task_logs";

export type StoredIngestionTaskLog = {
  id: string;
  task_id: string;
  provider?: string;
  account_id?: string;
  source?: string;
  status?: string;
  started_at?: string | null;
  finished_at?: string | null;
  result?: unknown;
  error?: string | null;
  timestamp?: string | null;
};

function asRecord(value: unknown): Record<string, unknown> | null {
  if (!value || typeof value !== "object") {
    return null;
  }

  return value as Record<string, unknown>;
}

function normalizeStoredTaskLog(input: unknown): StoredIngestionTaskLog | null {
  const record = asRecord(input);
  if (!record) {
    return null;
  }

  const taskId = record.task_id ?? record.taskId;
  if (typeof taskId !== "string" || !taskId.trim()) {
    return null;
  }

  const idRaw = record.id;
  const id =
    typeof idRaw === "string" && idRaw.trim()
      ? idRaw
      : `${taskId}-${typeof record.timestamp === "string" ? record.timestamp : ""}`;

  return {
    id,
    task_id: taskId,
    provider: typeof record.provider === "string" ? record.provider : undefined,
    account_id: typeof record.account_id === "string" ? record.account_id : undefined,
    source: typeof record.source === "string" ? record.source : undefined,
    status: typeof record.status === "string" ? record.status : undefined,
    started_at: typeof record.started_at === "string" ? record.started_at : null,
    finished_at: typeof record.finished_at === "string" ? record.finished_at : null,
    result: record.result,
    error: typeof record.error === "string" ? record.error : null,
    timestamp: typeof record.timestamp === "string" ? record.timestamp : null,
  };
}

export function readIngestionTaskLogs(): StoredIngestionTaskLog[] {
  const raw = localStorage.getItem(INGESTION_TASK_LOGS_KEY);
  if (!raw) {
    return [];
  }

  const parsed = JSON.parse(raw) as unknown;
  if (!Array.isArray(parsed)) {
    return [];
  }

  return parsed
    .map(normalizeStoredTaskLog)
    .filter((item): item is StoredIngestionTaskLog => Boolean(item));
}

export function writeIngestionTaskLogs(logs: StoredIngestionTaskLog[]): void {
  localStorage.setItem(INGESTION_TASK_LOGS_KEY, JSON.stringify(logs));
}

export function upsertIngestionTaskLog(
  taskId: string,
  updates: Partial<StoredIngestionTaskLog> = {},
): void {
  if (!taskId.trim()) {
    return;
  }

  const current = readIngestionTaskLogs();
  const index = current.findIndex((item) => item.task_id === taskId);
  const now = new Date().toISOString();

  const base: StoredIngestionTaskLog =
    index >= 0
      ? current[index]
      : {
          id: `${taskId}-${now}`,
          task_id: taskId,
          timestamp: now,
        };

  const next: StoredIngestionTaskLog = {
    ...base,
    ...updates,
    task_id: taskId,
    id: base.id,
    timestamp: updates.timestamp ?? base.timestamp ?? now,
  };

  if (index >= 0) {
    current[index] = next;
  } else {
    current.unshift(next);
  }

  writeIngestionTaskLogs(current.slice(0, 200));
}