import { useMemo, useState } from "react";
import { Loader2, Download } from "lucide-react";

import { Layout } from "@/components/layout-sidebar";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { useJobStatus } from "@/hooks/use-job-status";
import { buildAuthHeaders } from "@/lib/auth-token";

type CreateJobResponse = {
  jobId: string;
  status: string;
  createdAt: string;
};

function buildDownloadUrl(rawUrl: string | null | undefined): string | null {
  if (!rawUrl) return null;
  if (rawUrl.startsWith("http://") || rawUrl.startsWith("https://")) return rawUrl;
  return rawUrl;
}

export default function DemoPage() {
  const [jobId, setJobId] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const { job, error: pollingError, isPolling } = useJobStatus(jobId);

  const progressValue = job?.progress ?? (isSubmitting ? 5 : 0);
  const statusText = job?.status ?? (isSubmitting ? "queued" : "idle");
  const isJobRunning = statusText === "queued" || statusText === "processing";
  const isBusy = isSubmitting || isPolling || isJobRunning;

  const downloadUrl = useMemo(() => {
    return buildDownloadUrl(job?.downloadUrl ?? job?.result_json?.downloadUrl as string | undefined);
  }, [job]);

  const inlineError = submitError || pollingError;

  const handleGenerate = async () => {
    setSubmitError(null);
    setJobId(null);
    setIsSubmitting(true);

    try {
      const response = await fetch(`/api/v1/deck/generate`, {
        method: "POST",
        headers: buildAuthHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({ templateId: 1 }),
      });

      if (!response.ok) {
        const errorPayload = await response.json().catch(() => ({ message: "Failed to create deck job" }));
        throw new Error(errorPayload.message || "Failed to create deck job");
      }

      const payload = (await response.json()) as CreateJobResponse;
      setJobId(payload.jobId);
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : "Failed to create deck job");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <Layout>
      <div className="max-w-3xl space-y-6">
        <div>
          <h1 className="text-3xl font-bold font-display">Async Job Demo</h1>
          <p className="text-muted-foreground mt-1">
            Trigger deck generation and watch live worker progress updates.
          </p>
        </div>

        <Card className="shadow-sm border-border/60">
          <CardHeader>
            <CardTitle>Deck Generation</CardTitle>
            <CardDescription>
              Uses background workers and job polling from FastAPI + Celery.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-5">
            <div className="flex items-center gap-3">
              <Button onClick={handleGenerate} disabled={isBusy}>
                {isBusy ? (
                  <>
                    <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                    Generating...
                  </>
                ) : (
                  "Generate Deck"
                )}
              </Button>

              {jobId && (
                <p className="text-xs text-muted-foreground break-all">
                  Job ID: {jobId}
                </p>
              )}
            </div>

            <div className="space-y-2">
              <div className="flex items-center justify-between text-sm">
                <span className="font-medium capitalize">Status: {statusText}</span>
                <span className="text-muted-foreground">{progressValue}%</span>
              </div>
              <Progress value={progressValue} className="h-3" />
            </div>

            {inlineError && (
              <Alert variant="destructive">
                <AlertTitle>Job Error</AlertTitle>
                <AlertDescription>{inlineError}</AlertDescription>
              </Alert>
            )}

            {job?.status === "failed" && job.error_text && (
              <Alert variant="destructive">
                <AlertTitle>Generation Failed</AlertTitle>
                <AlertDescription>{job.error_text}</AlertDescription>
              </Alert>
            )}

            {job?.status === "succeeded" && downloadUrl && (
              <Button
                className="gap-2"
                onClick={() => window.open(downloadUrl, "_blank", "noopener,noreferrer")}
              >
                <Download className="h-4 w-4" />
                Download deck
              </Button>
            )}
          </CardContent>
        </Card>
      </div>
    </Layout>
  );
}
