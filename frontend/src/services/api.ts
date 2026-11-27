import type {
  DataQualityReport,
  ExecutiveSummary,
  FraudPatternsResponse,
  PaginatedTransactions,
  RulePerformanceResponse,
  RuleWeightsConfig,
  SqlAnalyticsResponse,
  TransactionDetail,
  UploadResponse,
} from '../types/fraud';

const API_BASE = import.meta.env.VITE_API_BASE_URL || '';

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${url}`, init);
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const payload = await res.json();
      if (payload?.detail) detail = String(payload.detail);
    } catch {
      // ignore non-json body
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export const api = {
  getSummary: () => requestJson<ExecutiveSummary>('/api/summary'),
  getDataQuality: () => requestJson<DataQualityReport>('/api/data-quality'),
  getFraudPatterns: (params: { risk_level?: string; time_bucket?: string; only_flagged?: boolean } = {}) => {
    const qs = new URLSearchParams();
    if (params.risk_level && params.risk_level !== 'All') qs.set('risk_level', params.risk_level);
    if (params.time_bucket && params.time_bucket !== 'All') qs.set('time_bucket', params.time_bucket);
    if (params.only_flagged) qs.set('only_flagged', 'true');
    const query = qs.toString();
    return requestJson<FraudPatternsResponse>(`/api/fraud-patterns${query ? `?${query}` : ''}`);
  },
  getRulePerformance: () => requestJson<RulePerformanceResponse>('/api/rule-performance'),
  getSqlAnalytics: () => requestJson<SqlAnalyticsResponse>('/api/sql-analytics'),
  getTransactions: (params: Record<string, string | number | undefined>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '' && v !== 'All') {
        qs.set(k, String(v));
      }
    });
    return requestJson<PaginatedTransactions>(`/api/transactions?${qs.toString()}`);
  },
  getTransactionDetail: (id: number) => requestJson<TransactionDetail>(`/api/transactions/${id}`),
  uploadCsv: async (file: File): Promise<UploadResponse> => {
    const form = new FormData();
    form.append('file', file);
    return requestJson<UploadResponse>('/api/upload', {
      method: 'POST',
      body: form,
    });
  },
  reprocessPipeline: (payload: {
    source: 'demo' | 'uploaded';
    weights?: RuleWeightsConfig;
    flag_threshold_score?: number;
    midnight_start_hour?: number;
    midnight_end_hour?: number;
    velocity_window_seconds?: number;
    velocity_min_count?: number;
  }) =>
    requestJson<{ summary: ExecutiveSummary; data_quality: DataQualityReport }>('/api/process', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  getExportUrl: (format: 'cleaned' | 'powerbi') => `${API_BASE}/api/export?format=${format}`,
};
