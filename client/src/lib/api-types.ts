export type JobStatus = "queued" | "processing" | "succeeded" | "failed";

export interface DeckGenerateRequest {
  templateId: number;
  startDate?: string;
  endDate?: string;
  projectId?: number;
}

export interface DeckGenerateImmediateResponse {
  downloadUrl: string;
  filename: string;
}

export interface DeckGenerateProcessingResponse {
  jobId: string;
  status: "processing";
}

export interface JobStatusResponse {
  id: string;
  type: string;
  status: JobStatus;
  progress: number;
  input_json: Record<string, unknown>;
  result_json: {
    filename?: string;
    filePath?: string;
    downloadUrl?: string;
    [key: string]: unknown;
  } | null;
  downloadUrl?: string | null;
  error_text: string | null;
  created_by: number;
  created_at: string;
  updated_at: string;
  started_at: string | null;
  completed_at?: string | null;
  finished_at?: string | null;
}
