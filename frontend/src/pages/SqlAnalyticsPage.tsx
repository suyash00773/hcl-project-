import { Database, Terminal } from 'lucide-react';
import { useEffect, useState } from 'react';
import { ErrorState, LoadingState } from '../components/LoadingState';
import { RiskBadge, StatusPill } from '../components/RiskBadge';
import { api } from '../services/api';
import type { SqlAnalyticsResponse } from '../types/fraud';

export function SqlAnalyticsPage({ datasetVersion }: { datasetVersion: string }) {
  const [data, setData] = useState<SqlAnalyticsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await api.getSqlAnalytics());
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to execute SQL analytics queries.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void load();
  }, [datasetVersion]);

  if (loading) return <LoadingState message="Running relational SQL views and window functions..." />;
  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!data) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex items-center gap-2.5">
          <Database className="h-5 w-5 text-navy-700" />
          <div>
            <h2 className="text-sm font-bold text-slate-900">Relational SQL & Window Function Analytics</h2>
            <p className="text-xs text-slate-500">Execution Mode: {data.execution_mode}</p>
          </div>
        </div>
        <span className="rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700">
          Live SQL Views Active
        </span>
      </div>

      {/* SQL Window Function Velocity Anomalies */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-bold text-slate-900">
              Velocity Anomalies (SQL Window Function: 300s Rolling Cohort)
            </h3>
            <p className="text-xs text-slate-500">
              Computed via <code>COUNT(*) OVER (PARTITION BY velocity_group_key ORDER BY tx_time_seconds RANGE BETWEEN 300 PRECEDING AND CURRENT ROW)</code>
            </p>
          </div>
        </div>

        <div className="mt-4 overflow-x-auto">
          {data.velocity_anomalies.length === 0 ? (
            <p className="py-4 text-xs text-slate-500">No cohorts exceeded the 4+ transaction rolling 5-minute threshold.</p>
          ) : (
            <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
              <thead className="bg-slate-50 font-semibold text-slate-600">
                <tr>
                  <th className="px-3 py-2">Tx ID</th>
                  <th className="px-3 py-2">Cohort Key</th>
                  <th className="px-3 py-2">Timestamp</th>
                  <th className="px-3 py-2">5m Rolling Count</th>
                  <th className="px-3 py-2">5m Rolling Vol</th>
                  <th className="px-3 py-2">Gap Since Prev</th>
                  <th className="px-3 py-2">Amount</th>
                  <th className="px-3 py-2">Actual</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.velocity_anomalies.slice(0, 12).map((row) => (
                  <tr key={row.transaction_id}>
                    <td className="px-3 py-2 font-mono font-semibold">#{row.transaction_id}</td>
                    <td className="px-3 py-2 font-mono text-[11px] text-slate-600">{row.velocity_group_key}</td>
                    <td className="px-3 py-2 text-slate-600">{row.tx_timestamp_iso.replace('T', ' ')}</td>
                    <td className="px-3 py-2 font-bold text-orange-700 tabular-nums">{row.rolling_5min_tx_count}</td>
                    <td className="px-3 py-2 tabular-nums">${row.rolling_5min_amount.toLocaleString()}</td>
                    <td className="px-3 py-2 tabular-nums">
                      {row.seconds_since_prev_tx !== null ? `${row.seconds_since_prev_tx}s` : '—'}
                    </td>
                    <td className="px-3 py-2 font-semibold tabular-nums">${row.amount.toFixed(2)}</td>
                    <td className="px-3 py-2">
                      <StatusPill positive={row.fraud_label === 1} positiveLabel="Fraud" negativeLabel="Legit" />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>

      {/* Top Suspicious + Hourly View */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-bold text-slate-900">VW_HOURLY_FRAUD_ANALYSIS</h3>
          <p className="text-xs text-slate-500">Hourly transaction volume, fraud rate, and average risk score</p>
          <div className="mt-4 max-h-80 overflow-y-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
              <thead className="sticky top-0 bg-slate-50 font-semibold text-slate-600">
                <tr>
                  <th className="px-3 py-2">Hour</th>
                  <th className="px-3 py-2">Bucket</th>
                  <th className="px-3 py-2">Total</th>
                  <th className="px-3 py-2">Fraud</th>
                  <th className="px-3 py-2">Rate %</th>
                  <th className="px-3 py-2">Avg Risk</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.hourly_fraud_stats.map((h) => (
                  <tr key={h.tx_hour}>
                    <td className="px-3 py-2 font-mono font-semibold">{String(h.tx_hour).padStart(2, '0')}:00</td>
                    <td className="px-3 py-2 text-slate-600">{h.time_bucket}</td>
                    <td className="px-3 py-2 tabular-nums">{h.total_transactions.toLocaleString()}</td>
                    <td className="px-3 py-2 font-semibold text-red-600 tabular-nums">{h.actual_fraud_count}</td>
                    <td className="px-3 py-2 tabular-nums">{h.fraud_rate_pct.toFixed(3)}%</td>
                    <td className="px-3 py-2 tabular-nums">{h.avg_risk_score.toFixed(1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-bold text-slate-900">Top Suspicious Transactions (SQL Ranked)</h3>
          <p className="text-xs text-slate-500">Ordered by composite risk score, outlier score, and amount</p>
          <div className="mt-4 max-h-80 overflow-y-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
              <thead className="sticky top-0 bg-slate-50 font-semibold text-slate-600">
                <tr>
                  <th className="px-3 py-2">Tx ID</th>
                  <th className="px-3 py-2">Amount</th>
                  <th className="px-3 py-2">Score</th>
                  <th className="px-3 py-2">Risk</th>
                  <th className="px-3 py-2">Actual</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.top_suspicious_transactions.map((t) => (
                  <tr key={t.transaction_id}>
                    <td className="px-3 py-2 font-mono font-semibold">#{t.transaction_id}</td>
                    <td className="px-3 py-2 font-semibold tabular-nums">${t.amount.toFixed(2)}</td>
                    <td className="px-3 py-2 font-bold tabular-nums">{t.risk_score}</td>
                    <td className="px-3 py-2">
                      <RiskBadge level={t.risk_level} />
                    </td>
                    <td className="px-3 py-2">
                      <StatusPill positive={t.fraud_label === 1} positiveLabel="Fraud" negativeLabel="Legit" />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Oracle SQL Reference Block */}
      <div className="rounded-xl border border-slate-200 bg-slate-900 p-5 text-slate-100 shadow-sm">
        <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slate-300">
          <Terminal className="h-4 w-4 text-emerald-400" />
          Oracle SQL Star-Schema & Window Query Reference (database/04_analysis_queries.sql)
        </div>
        <pre className="mt-3 overflow-x-auto text-[11px] leading-relaxed text-slate-300">
{`SELECT transaction_id, velocity_group_key, tx_time_seconds, amount,
       COUNT(*) OVER (
           PARTITION BY velocity_group_key
           ORDER BY tx_time_seconds
           RANGE BETWEEN 300 PRECEDING AND CURRENT ROW
       ) AS rolling_5min_tx_count,
       tx_time_seconds - LAG(tx_time_seconds) OVER (
           PARTITION BY velocity_group_key
           ORDER BY tx_time_seconds
       ) AS seconds_since_prev_tx
FROM FACT_TRANSACTIONS
ORDER BY rolling_5min_tx_count DESC FETCH FIRST 25 ROWS ONLY;`}
        </pre>
      </div>
    </div>
  );
}
