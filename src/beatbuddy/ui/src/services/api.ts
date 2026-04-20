export type StageStatus = "pending" | "running" | "success" | "failed" | "skipped";
export type JobRunStatus = "running" | "completed" | "failed";
export type ExportMode = "multi-part" | "opb";

export interface HealthResponse {
  status: string;
  version: string;
}

export interface CreateJobResponse {
  job_id: string;
}

export interface JobSummary {
  id: string;
  created_at: string;
  input: string;
}

export interface JobStatusResponse {
  job_id: string;
  status: JobRunStatus;
  progress_pct: number;
  current_stage: string | null;
  stages: Record<string, StageStatus>;
}

export interface CreateJobParams {
  targetBpm?: number;
  drumsetPreset?: string;
  exportMode?: ExportMode;
  humanize?: boolean;
  humanizeStrength?: number;
  openaiEnabled?: boolean;
}

const DEFAULT_API_BASE = "http://127.0.0.1:8000";
export const API_BASE =
  (process.env.NEXT_PUBLIC_BEATBUDDY_API_BASE ?? DEFAULT_API_BASE).replace(/\/$/, "");

function buildUrl(path: string): string {
  return `${API_BASE}${path}`;
}

async function parseJsonResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let message = `Request failed with status ${response.status}`;
    try {
      const payload = (await response.json()) as { detail?: string };
      if (payload.detail) {
        message = payload.detail;
      }
    } catch {
      // Ignore JSON parsing issues and keep the HTTP-status fallback.
    }
    throw new Error(message);
  }

  return (await response.json()) as T;
}

export function buildLogsWebSocketUrl(jobId: string): string {
  const websocketBase = API_BASE.replace(/^http/, "ws");
  return `${websocketBase}/jobs/${jobId}/logs`;
}

export const api = {
  async health(): Promise<HealthResponse> {
    const response = await fetch(buildUrl("/health"));
    return parseJsonResponse<HealthResponse>(response);
  },

  async listJobs(): Promise<JobSummary[]> {
    const response = await fetch(buildUrl("/jobs"));
    return parseJsonResponse<JobSummary[]>(response);
  },

  async getJobStatus(jobId: string): Promise<JobStatusResponse> {
    const response = await fetch(buildUrl(`/jobs/${jobId}`));
    return parseJsonResponse<JobStatusResponse>(response);
  },

  async createJob(file: File, params: CreateJobParams = {}): Promise<CreateJobResponse> {
    const formData = new FormData();
    formData.append("file", file);

    const queryParams = new URLSearchParams();
    if (params.targetBpm !== undefined) {
      queryParams.set("target_bpm", String(params.targetBpm));
    }
    if (params.drumsetPreset) {
      queryParams.set("drumset_preset", params.drumsetPreset);
    }
    if (params.exportMode) {
      queryParams.set("export_mode", params.exportMode);
    }
    if (params.humanize !== undefined) {
      queryParams.set("humanize", String(params.humanize));
    }
    if (params.humanizeStrength !== undefined) {
      queryParams.set("humanize_strength", String(params.humanizeStrength));
    }
    if (params.openaiEnabled !== undefined) {
      queryParams.set("openai_enabled", String(params.openaiEnabled));
    }

    const query = queryParams.toString();
    const response = await fetch(buildUrl(query ? `/jobs?${query}` : "/jobs"), {
      method: "POST",
      body: formData,
    });
    return parseJsonResponse<CreateJobResponse>(response);
  },
};
