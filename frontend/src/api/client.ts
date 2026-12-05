import {
  ApiErrorBody,
  AuditListResponse,
  AuditMetricsResponse,
  AuditRecordResponse,
  AuditSubmitRequest,
  HealthResponse,
  OverallAuditOutcome,
  PolicyListResponse,
} from '../types/compliance';

export class VoxGuardApiError extends Error {
  public readonly status: number;
  public readonly code: string;
  public readonly details?: unknown;

  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message);
    this.name = 'VoxGuardApiError';
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

async function requestJson<T>(input: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(input, {
      ...init,
      headers: {
        Accept: 'application/json',
        ...(init?.body ? { 'Content-Type': 'application/json' } : {}),
        ...(init?.headers ?? {}),
      },
    });
  } catch (err) {
    const message =
      err instanceof Error ? err.message : 'Network error connecting to VoxGuard API.';
    throw new VoxGuardApiError(0, 'NETWORK_ERROR', message);
  }

  let parsed: unknown = null;
  const contentType = response.headers.get('content-type') ?? '';
  if (contentType.includes('application/json')) {
    try {
      parsed = await response.json();
    } catch {
      parsed = null;
    }
  }

  if (!response.ok) {
    const apiErr = parsed as ApiErrorBody | null;
    if (apiErr && typeof apiErr === 'object' && apiErr.error) {
      throw new VoxGuardApiError(
        response.status,
        apiErr.error.code || `HTTP_${response.status}`,
        apiErr.error.message || `API request failed with status ${response.status}`,
        apiErr.error.details
      );
    }
    throw new VoxGuardApiError(
      response.status,
      `HTTP_${response.status}`,
      `API request failed with status ${response.status}`
    );
  }

  return parsed as T;
}

export interface ListAuditsParams {
  limit?: number;
  offset?: number;
  outcome?: OverallAuditOutcome;
  queue?: string;
  conversation_id?: string;
}

export const voxguardApi = {
  getHealth(): Promise<HealthResponse> {
    return requestJson<HealthResponse>('/health');
  },

  getPolicies(): Promise<PolicyListResponse> {
    return requestJson<PolicyListResponse>('/api/v1/policies');
  },

  getMetrics(): Promise<AuditMetricsResponse> {
    return requestJson<AuditMetricsResponse>('/api/v1/metrics');
  },

  listAudits(params: ListAuditsParams = {}): Promise<AuditListResponse> {
    const query = new URLSearchParams();
    if (params.limit !== undefined) query.set('limit', String(params.limit));
    if (params.offset !== undefined) query.set('offset', String(params.offset));
    if (params.outcome) query.set('outcome', params.outcome);
    if (params.queue) query.set('queue', params.queue);
    if (params.conversation_id) query.set('conversation_id', params.conversation_id);
    const qs = query.toString();
    return requestJson<AuditListResponse>(`/api/v1/audits${qs ? `?${qs}` : ''}`);
  },

  getAuditById(auditId: string): Promise<AuditRecordResponse> {
    return requestJson<AuditRecordResponse>(
      `/api/v1/audits/${encodeURIComponent(auditId)}`
    );
  },

  submitAudit(payload: AuditSubmitRequest): Promise<AuditRecordResponse> {
    return requestJson<AuditRecordResponse>('/api/v1/audits', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },
};
