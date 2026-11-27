import { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { ErrorState, LoadingState } from '../components/LoadingState';
import { api } from '../services/api';
import type { FraudPatternsResponse } from '../types/fraud';

const RISK_COLORS: Record<string, string> = {
  Low: '#059669',
  Medium: '#D97706',
  High: '#EA580C',
  Critical: '#DC2626',
};

export function FraudPatternsPage({ datasetVersion }: { datasetVersion: string }) {
  const [patterns, setPatterns] = useState<FraudPatternsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [riskLevel, setRiskLevel] = useState('All');
  const [timeBucket, setTimeBucket] = useState('All');
  const [onlyFlagged, setOnlyFlagged] = useState(false);

  const fetchPatterns = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getFraudPatterns({
        risk_level: riskLevel,
        time_bucket: timeBucket,
        only_flagged: onlyFlagged,
      });
      setPatterns(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load fraud pattern analytics.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void fetchPatterns();
  }, [datasetVersion, riskLevel, timeBucket, onlyFlagged]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-4 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div>
          <label className="block text-[11px] font-semibold uppercase text-slate-500">Risk Level</label>
          <select
            value={riskLevel}
            onChange={(e) => setRiskLevel(e.target.value)}
            className="mt-1 rounded-md border border-slate-300 px-3 py-1.5 text-sm"
          >
            <option value="All">All Levels</option>
            <option value="Low">Low</option>
            <option value="Medium">Medium</option>
            <option value="High">High</option>
            <option value="Critical">Critical</option>
          </select>
        </div>

        <div>
          <label className="block text-[11px] font-semibold uppercase text-slate-500">Time Bucket</label>
          <select
            value={timeBucket}
            onChange={(e) => setTimeBucket(e.target.value)}
            className="mt-1 rounded-md border border-slate-300 px-3 py-1.5 text-sm"
          >
            <option value="All">All Time Buckets</option>
            <option value="Late Night (00-05)">Late Night (00-05)</option>
            <option value="Morning (06-11)">Morning (06-11)</option>
            <option value="Afternoon (12-17)">Afternoon (12-17)</option>
            <option value="Evening (18-23)">Evening (18-23)</option>
          </select>
        </div>

        <label className="mt-4 flex cursor-pointer items-center gap-2 text-sm font-medium text-slate-700">
          <input
            type="checkbox"
            checked={onlyFlagged}
            onChange={(e) => setOnlyFlagged(e.target.checked)}
            className="h-4 w-4 rounded border-slate-300 text-navy-700"
          />
          Show Flagged Transactions Only
        </label>
      </div>

      {loading ? (
        <LoadingState message="Computing multidimensional fraud patterns..." />
      ) : error ? (
        <ErrorState message={error} onRetry={fetchPatterns} />
      ) : (
        patterns && (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="text-sm font-bold text-slate-900">Fraud by Hour</h3>
              <p className="text-xs text-slate-500">Fraud count and hourly fraud rate (%)</p>
              <div className="mt-4 h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={patterns.fraud_by_hour}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="hour" tick={{ fontSize: 11 }} tickFormatter={(h) => `${h}h`} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Line type="monotone" dataKey="fraud_count" name="Actual Fraud" stroke="#DC2626" strokeWidth={2} />
                    <Line type="monotone" dataKey="fraud_rate_pct" name="Fraud Rate %" stroke="#1E3A5F" strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="text-sm font-bold text-slate-900">Fraud by Amount Range</h3>
              <p className="text-xs text-slate-500">Fraud rate % and flagged alerts across spending tiers</p>
              <div className="mt-4 h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={patterns.fraud_by_amount_range}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="amount_range" tick={{ fontSize: 10 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Bar dataKey="fraud_count" name="Actual Fraud" fill="#DC2626" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="flagged_count" name="Flagged Alerts" fill="#EA580C" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="text-sm font-bold text-slate-900">Fraud Rate by Time Bucket</h3>
              <p className="text-xs text-slate-500">Midnight window vs daytime segments</p>
              <div className="mt-4 h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={patterns.fraud_by_time_bucket}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="time_bucket" tick={{ fontSize: 10 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Bar dataKey="fraud_rate_pct" name="Fraud Rate (%)" fill="#1E3A5F" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="fraud_count" name="Fraud Count" fill="#DC2626" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="text-sm font-bold text-slate-900">Fraud Rule Frequency & Risk Distribution</h3>
              <p className="text-xs text-slate-500">Rule triggers and resulting risk tier counts</p>
              <div className="mt-4 h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={patterns.risk_distribution}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="risk_level" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="total_transactions" name="Total Tx" radius={[4, 4, 0, 0]}>
                      {patterns.risk_distribution.map((r) => (
                        <Cell key={r.risk_level} fill={RISK_COLORS[r.risk_level] || '#1E3A5F'} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="text-sm font-bold text-slate-900">Duplicate Transaction Analysis</h3>
              <p className="text-xs text-slate-500">Rapid repeat signatures classified as Duplicate / Suspicious</p>
              <div className="mt-4 overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
                  <thead className="bg-slate-50 font-semibold text-slate-600">
                    <tr>
                      <th className="px-3 py-2">Category</th>
                      <th className="px-3 py-2">Total Tx</th>
                      <th className="px-3 py-2">Actual Fraud</th>
                      <th className="px-3 py-2">Flagged</th>
                      <th className="px-3 py-2">Avg Amount</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {patterns.duplicate_analysis.map((row) => (
                      <tr key={row.category}>
                        <td className="px-3 py-2.5 font-semibold text-slate-800">{row.category}</td>
                        <td className="px-3 py-2.5 tabular-nums">{row.total_transactions.toLocaleString()}</td>
                        <td className="px-3 py-2.5 font-semibold text-red-600 tabular-nums">{row.fraud_count}</td>
                        <td className="px-3 py-2.5 tabular-nums">{row.flagged_count}</td>
                        <td className="px-3 py-2.5 tabular-nums">${row.avg_amount.toFixed(2)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="text-sm font-bold text-slate-900">Statistical Outlier Analysis</h3>
              <p className="text-xs text-slate-500">Fraud concentration across robust multivariate outlier score bands</p>
              <div className="mt-4 h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={patterns.outlier_analysis}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="outlier_band" tick={{ fontSize: 10 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Bar dataKey="fraud_count" name="Actual Fraud" fill="#DC2626" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="flagged_count" name="Flagged Alerts" fill="#1E3A5F" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        )
      )}
    </div>
  );
}
