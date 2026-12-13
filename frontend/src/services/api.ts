import type {
  AnalysisHistoryItem,
  AnalysisStatus,
  AuthResponse,
  HiringRequestPayload,
  JobPosting,
  ReportEnvelope,
  SafeConfig,
  SearchPlan,
  StartAnalysisResponse,
  UserProfile,
} from "../types/scout";

const API_BASE =
  (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/+$/, "") ||
  "";

const TOKEN_STORAGE_KEY = "tms_auth_token";

export function getStoredToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token: string | null): void {
  try {
    if (token) {
      localStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      localStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    // ignore storage errors
  }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(init?.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
  });

  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const body = (await response.json()) as { detail?: string };
      if (body?.detail) {
        detail = body.detail;
      }
    } catch {
      // ignore non-json error bodies
    }
    throw new Error(detail);
  }
  return (await response.json()) as T;
}

export const scoutApi = {
  // Authentication
  async signup(payload: {
    name: string;
    email: string;
    password: string;
    role_title?: string;
  }): Promise<AuthResponse> {
    const res = await requestJson<AuthResponse>("/api/auth/signup", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    setStoredToken(res.access_token);
    return res;
  },

  async login(payload: { email: string; password: string }): Promise<AuthResponse> {
    const res = await requestJson<AuthResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    setStoredToken(res.access_token);
    return res;
  },

  async logout(): Promise<void> {
    try {
      await requestJson<{ status: string }>("/api/auth/logout", {
        method: "POST",
      });
    } finally {
      setStoredToken(null);
    }
  },

  getMe(): Promise<UserProfile> {
    return requestJson<UserProfile>("/api/auth/me");
  },

  // Scouting API
  getConfig(): Promise<SafeConfig> {
    return requestJson<SafeConfig>("/api/config");
  },

  listAnalyses(limit = 25): Promise<AnalysisHistoryItem[]> {
    return requestJson<AnalysisHistoryItem[]>(`/api/analyses?limit=${limit}`);
  },

  startAnalysis(payload: HiringRequestPayload): Promise<StartAnalysisResponse> {
    return requestJson<StartAnalysisResponse>("/api/analysis/start?background=true", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  resumeClarification(
    threadId: string,
    answers: Record<string, string>
  ): Promise<StartAnalysisResponse> {
    return requestJson<StartAnalysisResponse>(
      `/api/analysis/${encodeURIComponent(threadId)}/resume?background=true`,
      {
        method: "POST",
        body: JSON.stringify({
          resume_type: "clarification",
          answers,
        }),
      }
    );
  },

  resumePlanApproval(
    threadId: string,
    approved: boolean,
    editedPlan?: SearchPlan
  ): Promise<StartAnalysisResponse> {
    return requestJson<StartAnalysisResponse>(
      `/api/analysis/${encodeURIComponent(threadId)}/resume?background=true`,
      {
        method: "POST",
        body: JSON.stringify({
          resume_type: "plan_approval",
          approved,
          edited_plan: editedPlan || null,
        }),
      }
    );
  },

  getStatus(threadId: string): Promise<AnalysisStatus> {
    return requestJson<AnalysisStatus>(
      `/api/analysis/${encodeURIComponent(threadId)}/status`
    );
  },

  getReport(threadId: string): Promise<ReportEnvelope> {
    return requestJson<ReportEnvelope>(
      `/api/analysis/${encodeURIComponent(threadId)}/report`
    );
  },

  getJobs(
    threadId: string,
    limit = 150,
    offset = 0
  ): Promise<{ thread_id: string; total: number; jobs: JobPosting[] }> {
    return requestJson<{ thread_id: string; total: number; jobs: JobPosting[] }>(
      `/api/analysis/${encodeURIComponent(threadId)}/jobs?limit=${limit}&offset=${offset}`
    );
  },
};
