import { Layout } from "@/components/layout-sidebar";
import { useIngestionLogs, type IngestionLogItem } from "@/hooks/use-ingestion";
import { useEmailIngestionStatus } from "@/hooks/use-email-ingestion-status";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Card, CardHeader, CardTitle, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Loader2, RefreshCw } from "lucide-react";
import { format, formatDistanceToNowStrict } from "date-fns";
import { useMemo, useState } from "react";
import { cn } from "@/lib/utils";

type IngestionStatus = "PENDING" | "STARTED" | "SUCCESS" | "FAILURE";

type IngestionLogRow = {
  id: number | string;
  taskId?: string;
  task_id?: string;
  timestamp?: string | Date | null;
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

function getTaskId(log: IngestionLogRow): string {
  const candidate = log.taskId ?? log.task_id;
  return String(candidate || "");
}

function normalizeLegacyStatus(input: string | undefined): IngestionStatus {
  const value = (input || "").toLowerCase().trim();
  if (value === "started" || value === "processing") return "STARTED";
  if (value === "success" || value === "completed") return "SUCCESS";
  if (value === "failure" || value === "failed") return "FAILURE";
  return "PENDING";
}

function statusBadgeClass(status: IngestionStatus) {
  switch (status) {
    case "SUCCESS":
      return "bg-green-100 text-green-700 dark:bg-green-900/30 dark:text-green-400 border-green-200 dark:border-green-800";
    case "STARTED":
      return "bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-400 border-blue-200 dark:border-blue-800";
    case "FAILURE":
      return "bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400 border-red-200 dark:border-red-800";
    default:
      return "bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-400 border-gray-200 dark:border-gray-700";
  }
}

function summarizeResult(value: unknown): string {
  if (!value) return "In progress";
  if (typeof value === "string") return value;
  if (typeof value !== "object") return String(value);

  const record = value as Record<string, unknown>;
  const provider = typeof record.provider === "string" ? record.provider : undefined;
  const accountId = typeof record.account_id === "string" ? record.account_id : undefined;
  const ingested = typeof record.emails_ingested === "number" ? record.emails_ingested : undefined;
  const attachments =
    typeof record.attachments_ingested === "number" ? record.attachments_ingested : undefined;

  const parts = [
    provider ? `provider=${provider}` : null,
    accountId ? `account=${accountId}` : null,
    ingested !== undefined ? `emails=${ingested}` : null,
    attachments !== undefined ? `attachments=${attachments}` : null,
  ].filter(Boolean);

  return parts.length > 0 ? parts.join(" • ") : JSON.stringify(record);
}

function toNumber(value: unknown): number | undefined {
  if (typeof value === "number" && Number.isFinite(value)) return value;
  return undefined;
}

function summarizeSuccessResult(value: unknown): string {
  if (!value || typeof value !== "object") {
    return "Processed 0 emails, uploaded 0 attachments";
  }

  const record = value as Record<string, unknown>;
  const processed = toNumber(record.processed_count) ?? toNumber(record.emails_ingested) ?? 0;
  const uploaded =
    toNumber(record.attachments_uploaded_count) ?? toNumber(record.attachments_ingested) ?? 0;
  const fetched = toNumber(record.emails_fetched);
  const skipped = toNumber(record.emails_skipped);

  const base = `Processed ${processed} emails, uploaded ${uploaded} attachments`;
  const extras = [
    fetched !== undefined ? `fetched ${fetched}` : null,
    skipped !== undefined ? `skipped ${skipped}` : null,
  ].filter(Boolean);

  return extras.length > 0 ? `${base} (${extras.join(", ")})` : base;
}

function summarizeFailureResult(error: string | null, result: unknown): string {
  if (error) return error;
  if (result && typeof result === "object") {
    const record = result as Record<string, unknown>;
    if (typeof record.error === "string" && record.error.trim()) return record.error;
    if (typeof record.error_text === "string" && record.error_text.trim()) return record.error_text;
    if (typeof record.detail === "string" && record.detail.trim()) return record.detail;
    if (typeof record.message === "string" && record.message.trim()) return record.message;
  }
  return "Ingestion failed";
}

function summarizeLegacyDetails(log: IngestionLogRow): string {
  const legacyStatus = normalizeLegacyStatus(log.status);

  if (legacyStatus === "FAILURE") {
    return log.errorMessage || log.error || "Ingestion failed";
  }

  if (legacyStatus === "SUCCESS") {
    if (log.result) {
      return summarizeSuccessResult(log.result);
    }
    return "Processed successfully";
  }

  return "In progress";
}

function LogStatusRow({
  log,
  refreshKey,
}: {
  log: IngestionLogRow;
  refreshKey: number;
}) {
  const taskId = getTaskId(log);
  const {
    status,
    result,
    error,
    startedAt,
    finishedAt,
    isPolling,
    apiError,
  } = useEmailIngestionStatus(taskId, refreshKey);
  const hasTaskId = Boolean(taskId);

  const timestampValue =
    finishedAt ??
    startedAt ??
    log.finished_at ??
    log.started_at ??
    (log.timestamp ? String(log.timestamp) : null);
  const displayStatus = hasTaskId ? status : normalizeLegacyStatus(log.status);

  const source = useMemo(() => {
    if (log.provider || log.account_id) {
      return [log.provider, log.account_id].filter(Boolean).join(" / ");
    }

    if (result && typeof result === "object") {
      const record = result as Record<string, unknown>;
      const provider = typeof record.provider === "string" ? record.provider : null;
      const account = typeof record.account_id === "string" ? record.account_id : null;
      if (provider || account) {
        return [provider, account].filter(Boolean).join(" / ");
      }
    }
    return (log.source ?? log.sourceEmail) || "-";
  }, [result, log.provider, log.account_id, log.source, log.sourceEmail]);

  const details = hasTaskId
    ? displayStatus === "FAILURE"
      ? summarizeFailureResult(error, result)
      : displayStatus === "SUCCESS"
        ? summarizeSuccessResult(result)
        : "In progress"
    : summarizeLegacyDetails(log);

  return (
    <>
      {hasTaskId && apiError && (
        <TableRow>
          <TableCell colSpan={4}>
            <Alert variant="destructive" className="py-2">
              <AlertTitle className="text-sm">Polling error</AlertTitle>
              <AlertDescription className="text-xs">{apiError}</AlertDescription>
            </Alert>
          </TableCell>
        </TableRow>
      )}
      <TableRow>
        <TableCell className="font-mono text-xs">
          {timestampValue ? (
            <div className="space-y-0.5">
              <div>{format(new Date(timestampValue), "MMM d, HH:mm:ss")}</div>
              <div className="text-[10px] text-muted-foreground">
                {formatDistanceToNowStrict(new Date(timestampValue), { addSuffix: true })}
              </div>
            </div>
          ) : (
            "-"
          )}
        </TableCell>
        <TableCell>{source}</TableCell>
        <TableCell>
          <div className="flex items-center gap-2">
            <Badge variant="outline" className={cn("capitalize", statusBadgeClass(displayStatus))}>
              {displayStatus}
            </Badge>
            {hasTaskId && isPolling && <Loader2 className="w-3.5 h-3.5 animate-spin text-muted-foreground" />}
          </div>
        </TableCell>
        <TableCell className="text-sm text-muted-foreground max-w-md truncate">{details}</TableCell>
      </TableRow>
    </>
  );
}

export default function Logs() {
  const { data: logs, isLoading, refetch, isRefetching, error } = useIngestionLogs();
  const [refreshKey, setRefreshKey] = useState(0);
  const logRows = Array.isArray(logs) ? (logs as IngestionLogItem[] as IngestionLogRow[]) : [];

  const handleRefreshAll = async () => {
    await refetch();
    setRefreshKey((prev) => prev + 1);
  };

  return (
    <Layout>
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-3xl font-bold font-display">Ingestion Logs</h1>
          <p className="text-muted-foreground mt-1">Monitor email ingestion status and errors.</p>
        </div>
        <Button
          variant="outline"
          onClick={handleRefreshAll}
          disabled={isRefetching}
          className="gap-2"
        >
          <RefreshCw className={cn("w-4 h-4", isRefetching && "animate-spin")} />
          Refresh All
        </Button>
      </div>

      {error && (
        <Alert variant="destructive" className="mb-4">
          <AlertTitle>Failed to load logs</AlertTitle>
          <AlertDescription>
            {error instanceof Error ? error.message : "Unable to fetch ingestion logs."}
          </AlertDescription>
        </Alert>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Activity Log</CardTitle>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Timestamp</TableHead>
                <TableHead>Source</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Details</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {isLoading ? (
                <TableRow>
                  <TableCell colSpan={4} className="text-center py-8">
                    <Loader2 className="w-6 h-6 animate-spin mx-auto text-muted-foreground" />
                  </TableCell>
                </TableRow>
              ) : logRows.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={4} className="text-center py-8 text-muted-foreground">
                    No ingestion logs found.
                  </TableCell>
                </TableRow>
              ) : (
                logRows.map((log) => (
                  <LogStatusRow
                    key={getTaskId(log) || String(log.id)}
                    log={log}
                    refreshKey={refreshKey}
                  />
                ))
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </Layout>
  );
}
